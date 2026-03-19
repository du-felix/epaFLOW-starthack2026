"""Read SQL Server .bak backup files and extract table data.

Parses the raw data pages embedded in the backup file to extract rows
from the known epaCC import tables. This avoids needing SQL Server to
restore the backup.
"""
import os
import re
import struct

# Object ID → table mapping (discovered by analyzing the Hack2026.bak file)
# and column schema definitions for each table.

# Each table entry: (obj_id, pminlen, sql_table_name, fixed_cols, var_col_names)
# fixed_cols: list of (name, type, size) where type is 'bigint'|'smallint'|'int'|'datetime'|'numeric'
# var_col_names: ordered list of nvarchar column names (matches SQL Server column order)

_BAK_TABLE_DEFS = {}


def _build_table_defs(sql_schema_path):
    """Parse CreateImportTables.sql and build table definitions.

    Returns {obj_id: {sql_table, pminlen, fixed_cols, var_cols}}.
    """
    with open(sql_schema_path, 'r', encoding='utf-8') as f:
        sql = f.read()

    tables = {}
    parts = re.split(r'create\s+table\s+', sql, flags=re.IGNORECASE)

    for part in parts[1:]:
        m = re.match(r'(\w+)\s*\(', part)
        if not m:
            continue
        tbl_name = m.group(1)
        body = part[m.end():]

        fixed_cols = []
        var_cols = []
        for line in body.split('\n'):
            line = line.strip().rstrip(',')
            if not line or line.startswith('constraint') or line.startswith(')'):
                continue
            tokens = line.split()
            if len(tokens) < 2 or tokens[0].lower().startswith('constraint'):
                continue
            col_name = tokens[0]
            col_type = tokens[1].lower()
            if 'identity' in line.lower():
                continue  # skip auto-increment coId
            base_type = col_type.split('(')[0]
            if base_type in ('bigint', 'smallint', 'int', 'datetime'):
                fixed_cols.append((col_name, base_type))
            elif base_type == 'numeric':
                # Parse precision to determine storage size
                m2 = re.search(r'numeric\((\d+)', col_type)
                precision = int(m2.group(1)) if m2 else 18
                fixed_cols.append((col_name, f'numeric:{precision}'))
            elif base_type == 'nvarchar':
                var_cols.append(col_name)

        tables[tbl_name] = {
            'fixed_cols': fixed_cols,
            'var_cols': var_cols,
        }

    return tables


# Mapping from obj_id in the .bak to SQL table name
_OBJ_TABLE_MAP = {
    224: 'tbImportAcData',
    227: 'tbImportLabsData',
    230: 'tbImportIcd10Data',
    232: 'tbImportDeviceMotionData',
    234: 'tbImportDevice1HzMotionData',
    237: 'tbImportMedicationInpatientData',
    240: 'tbImportNursingDailyReportsData',
}

_PMINLEN_MAP = {
    224: 545,
    227: 20,
    230: 20,
    232: 28,
    234: 28,
    237: 20,
    240: 20,
}

_TYPE_SIZE = {
    'bigint': 8,
    'smallint': 2,
    'int': 4,
    'datetime': 8,
}


def _numeric_storage_size(precision):
    """SQL Server numeric storage: 1 byte sign + data bytes based on precision."""
    if precision <= 9:
        return 5   # 1 + 4
    elif precision <= 19:
        return 9   # 1 + 8
    elif precision <= 28:
        return 13  # 1 + 12
    else:
        return 17  # 1 + 16


def _read_fixed_value(data, offset, col_type):
    """Read a fixed-length value from row data."""
    if col_type == 'bigint':
        return struct.unpack_from('<q', data, offset)[0]
    elif col_type == 'smallint':
        return struct.unpack_from('<h', data, offset)[0]
    elif col_type == 'int':
        return struct.unpack_from('<i', data, offset)[0]
    elif col_type == 'datetime':
        # SQL Server datetime: uint32 ticks (300ths/sec) + int32 days since 1900-01-01
        ticks = struct.unpack_from('<I', data, offset)[0]
        days = struct.unpack_from('<i', data, offset + 4)[0]
        if days == 0 and ticks == 0:
            return None
        if days < -36500 or days > 200000:  # sanity check
            return None
        try:
            from datetime import datetime, timedelta
            base = datetime(1900, 1, 1)
            dt = base + timedelta(days=days, seconds=ticks / 300.0)
            return dt.strftime('%Y-%m-%d %H:%M:%S')
        except (OverflowError, ValueError):
            return None
    elif col_type.startswith('numeric'):
        # Parse precision from type string like 'numeric:6'
        parts = col_type.split(':')
        precision = int(parts[1]) if len(parts) > 1 else 18
        size = _numeric_storage_size(precision)
        raw = data[offset:offset + size]
        if len(raw) < size:
            return None
        # Byte 0: sign (1=positive, 0=negative)
        sign = raw[0]
        # Remaining bytes: value as little-endian integer
        data_bytes = size - 1  # exclude sign byte
        if data_bytes == 4:
            val_int = struct.unpack_from('<I', raw, 1)[0]
        elif data_bytes == 8:
            val_int = struct.unpack_from('<q', raw, 1)[0]
        else:
            val_int = int.from_bytes(raw[1:size], 'little')
        result = val_int / 1000.0  # scale=3
        if sign == 0:
            result = -result
        return result
    return None


def _is_null(null_bitmap, col_index):
    """Check if a column is NULL using the null bitmap."""
    byte_idx = col_index // 8
    bit_idx = col_index % 8
    if byte_idx >= len(null_bitmap):
        return True
    return bool(null_bitmap[byte_idx] & (1 << bit_idx))


def read_bak(bak_path, sql_schema_path):
    """Read a SQL Server .bak file and extract all table data.

    Returns {sql_table_name: [row_dict, ...]}.
    """
    table_defs = _build_table_defs(sql_schema_path)

    with open(bak_path, 'rb') as f:
        content = f.read()

    file_len = len(content)
    result = {name: [] for name in _OBJ_TABLE_MAP.values()}

    # Scan for valid data pages
    for pos in range(0, file_len - 8192):
        if content[pos + 1] != 1 or content[pos] not in (0, 1):
            continue

        slot_count = struct.unpack_from('<H', content, pos + 22)[0]
        pminlen = struct.unpack_from('<H', content, pos + 14)[0]
        obj_id = struct.unpack_from('<I', content, pos + 24)[0]

        if obj_id not in _OBJ_TABLE_MAP:
            continue
        if pminlen != _PMINLEN_MAP[obj_id]:
            continue
        if not (1 <= slot_count <= 500):
            continue

        page_end = pos + 8192
        if page_end > file_len:
            continue

        slot0_off = struct.unpack_from('<H', content, page_end - 2)[0]
        if not (96 <= slot0_off < 8000):
            continue

        row_abs = pos + slot0_off
        if row_abs + 4 > file_len:
            continue
        fixed_len = struct.unpack_from('<H', content, row_abs + 2)[0]
        if fixed_len != pminlen:
            continue

        sql_table = _OBJ_TABLE_MAP[obj_id]
        tdef = table_defs.get(sql_table)
        if not tdef:
            continue

        # Extract rows from this page
        for s in range(slot_count):
            slot_pos = page_end - 2 * (s + 1)
            if slot_pos < pos:
                break
            row_off = struct.unpack_from('<H', content, slot_pos)[0]
            ra = pos + row_off

            if ra + pminlen > file_len:
                continue

            row_data = content[ra:ra + min(pminlen + 2000, file_len - ra)]
            fl = struct.unpack_from('<H', row_data, 2)[0]
            if fl != pminlen:
                continue

            row_dict = {}

            # Read coId (always first, bigint, 8 bytes at offset 4)
            co_id = struct.unpack_from('<q', row_data, 4)[0]
            row_dict['coId'] = co_id

            # Read fixed-length columns
            offset = 12  # after header(4) + coId(8)
            col_idx = 1  # coId is col 0

            # Read null bitmap
            null_bm_start = pminlen
            if null_bm_start + 2 <= len(row_data):
                num_cols = struct.unpack_from('<H', row_data, null_bm_start)[0]
                bitmap_bytes = (num_cols + 7) // 8
                null_bitmap = row_data[null_bm_start + 2:null_bm_start + 2 + bitmap_bytes]
            else:
                num_cols = 0
                null_bitmap = b''

            for col_name, col_type in tdef['fixed_cols']:
                if col_type.startswith('numeric'):
                    parts = col_type.split(':')
                    prec = int(parts[1]) if len(parts) > 1 else 18
                    size = _numeric_storage_size(prec)
                else:
                    size = _TYPE_SIZE.get(col_type, 0)
                if offset + size <= pminlen:
                    if _is_null(null_bitmap, col_idx):
                        row_dict[col_name] = None
                    else:
                        val = _read_fixed_value(row_data, offset, col_type)
                        row_dict[col_name] = val
                offset += size
                col_idx += 1

            # Read variable-length columns (nvarchar)
            var_start = null_bm_start + 2 + len(null_bitmap)
            if var_start + 2 <= len(row_data):
                num_var = struct.unpack_from('<H', row_data, var_start)[0]
                if num_var > 0 and num_var < 200:
                    offsets = []
                    for v in range(num_var):
                        off_pos = var_start + 2 + v * 2
                        if off_pos + 2 <= len(row_data):
                            offsets.append(struct.unpack_from('<H', row_data, off_pos)[0])

                    var_data_start = var_start + 2 + num_var * 2
                    for v in range(min(num_var, len(tdef['var_cols']))):
                        end = offsets[v] if v < len(offsets) else var_data_start
                        start = offsets[v - 1] if v > 0 and v - 1 < len(offsets) else var_data_start
                        if start < end and end <= len(row_data):
                            try:
                                val = row_data[start:end].decode('utf-16-le', errors='replace')
                                # Fix double-encoded UTF-8 (UTF-8 bytes stored as UTF-16 chars)
                                try:
                                    val = val.encode('latin-1').decode('utf-8')
                                except (UnicodeDecodeError, UnicodeEncodeError):
                                    pass
                                row_dict[tdef['var_cols'][v]] = val
                            except Exception:
                                row_dict[tdef['var_cols'][v]] = None
                        else:
                            row_dict[tdef['var_cols'][v]] = None

            result[sql_table].append(row_dict)

    # Sort each table by coId
    for table_name in result:
        result[table_name].sort(key=lambda r: r.get('coId', 0))

    return result


def read_bak_default():
    """Read the Hack2026.bak file using default paths."""
    from django.conf import settings
    source_dir = os.path.join(settings.BASE_DIR.parent, 'source')
    bak_path = os.path.join(source_dir, 'Checkdata', 'Hack2026.bak')
    sql_path = os.path.join(source_dir, 'DB', 'CreateImportTables.sql')
    if not os.path.isfile(bak_path):
        return None
    return read_bak(bak_path, sql_path)
