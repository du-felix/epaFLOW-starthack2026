from django.db import models


class CaseData(models.Model):
    """tbCaseData — Patient/case master data."""
    e2i222 = models.BigIntegerField(null=True, blank=True)
    patient_id = models.BigIntegerField(null=True, blank=True)
    e2i223 = models.DateTimeField(null=True, blank=True)
    e2i228 = models.DateTimeField(null=True, blank=True)
    lastname = models.CharField(max_length=256, blank=True, default='')
    firstname = models.CharField(max_length=256, blank=True, default='')
    gender = models.CharField(max_length=256, blank=True, default='')
    date_of_birth = models.DateTimeField(null=True, blank=True)
    age_years = models.IntegerField(null=True, blank=True)
    type_of_stay = models.CharField(max_length=256, blank=True, default='')
    icd = models.CharField(max_length=256, blank=True, default='')
    drg_name = models.CharField(max_length=256, blank=True, default='')
    reclining_type = models.CharField(max_length=256, blank=True, default='')
    state = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'case_data'


class ImportAcData(models.Model):
    """tbImportAcData — epaAC care assessment data (235 columns)."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)

    # --- E0I fields (initial/demographic) ---
    e0i001 = models.SmallIntegerField(null=True, blank=True)
    e0i002 = models.SmallIntegerField(null=True, blank=True)
    e0i003 = models.SmallIntegerField(null=True, blank=True)
    e0i004 = models.SmallIntegerField(null=True, blank=True)
    e0i005 = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    e0i007 = models.SmallIntegerField(null=True, blank=True)
    e0i008 = models.SmallIntegerField(null=True, blank=True)
    e0i009 = models.SmallIntegerField(null=True, blank=True)
    e0i010 = models.SmallIntegerField(null=True, blank=True)
    e0i011 = models.SmallIntegerField(null=True, blank=True)
    e0i012 = models.SmallIntegerField(null=True, blank=True)
    e0i013 = models.SmallIntegerField(null=True, blank=True)
    e0i014 = models.SmallIntegerField(null=True, blank=True)
    e0i015 = models.SmallIntegerField(null=True, blank=True)
    e0i021 = models.SmallIntegerField(null=True, blank=True)
    e0i043 = models.SmallIntegerField(null=True, blank=True)
    e0i070 = models.SmallIntegerField(null=True, blank=True)
    e0i074 = models.SmallIntegerField(null=True, blank=True)
    e0i075 = models.SmallIntegerField(null=True, blank=True)
    e0i076 = models.SmallIntegerField(null=True, blank=True)
    e0i077 = models.SmallIntegerField(null=True, blank=True)
    e0i078 = models.SmallIntegerField(null=True, blank=True)
    e0i079 = models.SmallIntegerField(null=True, blank=True)
    e0i081 = models.SmallIntegerField(null=True, blank=True)
    e0i082 = models.SmallIntegerField(null=True, blank=True)
    e0i083 = models.SmallIntegerField(null=True, blank=True)
    e0i0116 = models.SmallIntegerField(null=True, blank=True)
    e0i0122 = models.SmallIntegerField(null=True, blank=True)
    e0i0134 = models.SmallIntegerField(null=True, blank=True)
    e0i0141 = models.SmallIntegerField(null=True, blank=True)
    e0i0150 = models.SmallIntegerField(null=True, blank=True)
    e0i0163 = models.SmallIntegerField(null=True, blank=True)
    e0i0168 = models.SmallIntegerField(null=True, blank=True)
    e0i0173 = models.SmallIntegerField(null=True, blank=True)
    e0i0178 = models.SmallIntegerField(null=True, blank=True)
    e0i0190 = models.SmallIntegerField(null=True, blank=True)
    e0i0241 = models.SmallIntegerField(null=True, blank=True)
    e0i0262 = models.SmallIntegerField(null=True, blank=True)
    e0i0266 = models.SmallIntegerField(null=True, blank=True)
    e0i0270 = models.SmallIntegerField(null=True, blank=True)
    e0i0276 = models.SmallIntegerField(null=True, blank=True)
    e0i0004 = models.CharField(max_length=512, blank=True, default='')
    e0i0071 = models.SmallIntegerField(null=True, blank=True)
    e0i0077 = models.SmallIntegerField(null=True, blank=True)
    e0i0081 = models.SmallIntegerField(null=True, blank=True)

    # --- E2I fields (assessment items) ---
    e2i001 = models.SmallIntegerField(null=True, blank=True)
    e2i002 = models.SmallIntegerField(null=True, blank=True)
    e2i003 = models.SmallIntegerField(null=True, blank=True)
    e2i004 = models.SmallIntegerField(null=True, blank=True)
    e2i005 = models.SmallIntegerField(null=True, blank=True)
    e2i006 = models.SmallIntegerField(null=True, blank=True)
    e2i007 = models.SmallIntegerField(null=True, blank=True)
    e2i008 = models.SmallIntegerField(null=True, blank=True)
    e2i009 = models.SmallIntegerField(null=True, blank=True)
    e2i010 = models.SmallIntegerField(null=True, blank=True)
    e2i011 = models.SmallIntegerField(null=True, blank=True)
    e2i012 = models.SmallIntegerField(null=True, blank=True)
    e2i013 = models.SmallIntegerField(null=True, blank=True)
    e2i014 = models.SmallIntegerField(null=True, blank=True)
    e2i015 = models.SmallIntegerField(null=True, blank=True)
    e2i017 = models.SmallIntegerField(null=True, blank=True)
    e2i018 = models.SmallIntegerField(null=True, blank=True)
    e2i019 = models.SmallIntegerField(null=True, blank=True)
    e2i020 = models.SmallIntegerField(null=True, blank=True)
    e2i021 = models.SmallIntegerField(null=True, blank=True)
    e2i022 = models.SmallIntegerField(null=True, blank=True)
    e2i023 = models.SmallIntegerField(null=True, blank=True)
    e2i024 = models.SmallIntegerField(null=True, blank=True)
    e2i025 = models.SmallIntegerField(null=True, blank=True)
    e2i026 = models.SmallIntegerField(null=True, blank=True)
    e2i027 = models.SmallIntegerField(null=True, blank=True)
    e2i028 = models.SmallIntegerField(null=True, blank=True)
    e2i029 = models.SmallIntegerField(null=True, blank=True)
    e2i030 = models.SmallIntegerField(null=True, blank=True)
    e2i031 = models.SmallIntegerField(null=True, blank=True)
    e2i032 = models.SmallIntegerField(null=True, blank=True)
    e2i033 = models.SmallIntegerField(null=True, blank=True)
    e2i034 = models.SmallIntegerField(null=True, blank=True)
    e2i035 = models.SmallIntegerField(null=True, blank=True)
    e2i036 = models.SmallIntegerField(null=True, blank=True)
    e2i037 = models.SmallIntegerField(null=True, blank=True)
    e2i038 = models.SmallIntegerField(null=True, blank=True)
    e2i039 = models.SmallIntegerField(null=True, blank=True)
    e2i040 = models.SmallIntegerField(null=True, blank=True)
    e2i041 = models.SmallIntegerField(null=True, blank=True)
    e2i042 = models.SmallIntegerField(null=True, blank=True)
    e2i043 = models.SmallIntegerField(null=True, blank=True)
    e2i044 = models.SmallIntegerField(null=True, blank=True)
    e2i045 = models.SmallIntegerField(null=True, blank=True)
    e2i046 = models.SmallIntegerField(null=True, blank=True)
    e2i047 = models.SmallIntegerField(null=True, blank=True)
    e2i048 = models.SmallIntegerField(null=True, blank=True)
    e2i049 = models.SmallIntegerField(null=True, blank=True)
    e2i050 = models.SmallIntegerField(null=True, blank=True)
    e2i051 = models.SmallIntegerField(null=True, blank=True)
    e2i052 = models.SmallIntegerField(null=True, blank=True)
    e2i053 = models.SmallIntegerField(null=True, blank=True)
    e2i054 = models.SmallIntegerField(null=True, blank=True)
    e2i055 = models.SmallIntegerField(null=True, blank=True)
    e2i056 = models.SmallIntegerField(null=True, blank=True)
    e2i057 = models.SmallIntegerField(null=True, blank=True)
    e2i058 = models.SmallIntegerField(null=True, blank=True)
    e2i059 = models.SmallIntegerField(null=True, blank=True)
    e2i060 = models.SmallIntegerField(null=True, blank=True)
    e2i061 = models.SmallIntegerField(null=True, blank=True)
    e2i062 = models.SmallIntegerField(null=True, blank=True)
    e2i063 = models.SmallIntegerField(null=True, blank=True)
    e2i064 = models.SmallIntegerField(null=True, blank=True)
    e2i065 = models.SmallIntegerField(null=True, blank=True)
    e2i066 = models.SmallIntegerField(null=True, blank=True)
    e2i067 = models.SmallIntegerField(null=True, blank=True)
    e2i068 = models.SmallIntegerField(null=True, blank=True)
    e2i069 = models.SmallIntegerField(null=True, blank=True)
    e2i070 = models.SmallIntegerField(null=True, blank=True)
    e2i071 = models.SmallIntegerField(null=True, blank=True)
    e2i072 = models.SmallIntegerField(null=True, blank=True)
    e2i073 = models.SmallIntegerField(null=True, blank=True)
    e2i074 = models.SmallIntegerField(null=True, blank=True)
    e2i075 = models.SmallIntegerField(null=True, blank=True)
    e2i076 = models.SmallIntegerField(null=True, blank=True)
    e2i077 = models.SmallIntegerField(null=True, blank=True)
    e2i078 = models.SmallIntegerField(null=True, blank=True)
    e2i079 = models.SmallIntegerField(null=True, blank=True)
    e2i080 = models.SmallIntegerField(null=True, blank=True)
    e2i081 = models.SmallIntegerField(null=True, blank=True)
    e2i082 = models.SmallIntegerField(null=True, blank=True)
    e2i083 = models.SmallIntegerField(null=True, blank=True)
    e2i084 = models.SmallIntegerField(null=True, blank=True)
    e2i085 = models.SmallIntegerField(null=True, blank=True)
    e2i086 = models.SmallIntegerField(null=True, blank=True)
    e2i087 = models.SmallIntegerField(null=True, blank=True)
    e2i088 = models.SmallIntegerField(null=True, blank=True)
    e2i089 = models.CharField(max_length=512, blank=True, default='')
    e2i090 = models.CharField(max_length=512, blank=True, default='')
    e2i091 = models.CharField(max_length=512, blank=True, default='')
    e2i092 = models.CharField(max_length=512, blank=True, default='')
    e2i093 = models.CharField(max_length=512, blank=True, default='')
    e2i094 = models.CharField(max_length=512, blank=True, default='')
    e2i095 = models.SmallIntegerField(null=True, blank=True)
    e2i096 = models.CharField(max_length=512, blank=True, default='')
    e2i097 = models.CharField(max_length=512, blank=True, default='')
    e2i098 = models.CharField(max_length=512, blank=True, default='')
    e2i099 = models.CharField(max_length=512, blank=True, default='')
    e2i100 = models.CharField(max_length=512, blank=True, default='')
    e2i101 = models.CharField(max_length=512, blank=True, default='')
    e2i102 = models.SmallIntegerField(null=True, blank=True)
    e2i103 = models.SmallIntegerField(null=True, blank=True)
    e2i104 = models.SmallIntegerField(null=True, blank=True)
    e2i105 = models.SmallIntegerField(null=True, blank=True)
    e2i106 = models.SmallIntegerField(null=True, blank=True)
    e2i107 = models.SmallIntegerField(null=True, blank=True)
    e2i108 = models.SmallIntegerField(null=True, blank=True)
    e2i109 = models.SmallIntegerField(null=True, blank=True)
    e2i110 = models.SmallIntegerField(null=True, blank=True)
    e2i111 = models.SmallIntegerField(null=True, blank=True)
    e2i112 = models.SmallIntegerField(null=True, blank=True)
    e2i113 = models.SmallIntegerField(null=True, blank=True)
    e2i114 = models.SmallIntegerField(null=True, blank=True)
    e2i115 = models.SmallIntegerField(null=True, blank=True)
    e2i116 = models.SmallIntegerField(null=True, blank=True)
    e2i117 = models.SmallIntegerField(null=True, blank=True)
    e2i118 = models.SmallIntegerField(null=True, blank=True)
    e2i119 = models.SmallIntegerField(null=True, blank=True)
    e2i121 = models.SmallIntegerField(null=True, blank=True)
    e2i122 = models.SmallIntegerField(null=True, blank=True)
    e2i123 = models.SmallIntegerField(null=True, blank=True)
    e2i124 = models.SmallIntegerField(null=True, blank=True)
    e2i125 = models.SmallIntegerField(null=True, blank=True)
    e2i126 = models.SmallIntegerField(null=True, blank=True)
    e2i127 = models.SmallIntegerField(null=True, blank=True)
    e2i128 = models.SmallIntegerField(null=True, blank=True)
    e2i129 = models.SmallIntegerField(null=True, blank=True)
    e2i130 = models.SmallIntegerField(null=True, blank=True)
    e2i131 = models.SmallIntegerField(null=True, blank=True)
    e2i132 = models.SmallIntegerField(null=True, blank=True)
    e2i133 = models.SmallIntegerField(null=True, blank=True)
    e2i134 = models.SmallIntegerField(null=True, blank=True)
    e2i135 = models.SmallIntegerField(null=True, blank=True)
    e2i136 = models.SmallIntegerField(null=True, blank=True)
    e2i137 = models.SmallIntegerField(null=True, blank=True)
    e2i138 = models.SmallIntegerField(null=True, blank=True)
    e2i139 = models.SmallIntegerField(null=True, blank=True)
    e2i140 = models.SmallIntegerField(null=True, blank=True)
    e2i141 = models.SmallIntegerField(null=True, blank=True)
    e2i142 = models.SmallIntegerField(null=True, blank=True)
    e2i143 = models.SmallIntegerField(null=True, blank=True)
    e2i144 = models.SmallIntegerField(null=True, blank=True)
    e2i145 = models.SmallIntegerField(null=True, blank=True)
    e2i146 = models.SmallIntegerField(null=True, blank=True)
    e2i147 = models.SmallIntegerField(null=True, blank=True)
    e2i148 = models.SmallIntegerField(null=True, blank=True)
    e2i150 = models.SmallIntegerField(null=True, blank=True)
    e2i151 = models.SmallIntegerField(null=True, blank=True)
    e2i152 = models.SmallIntegerField(null=True, blank=True)
    e2i154 = models.SmallIntegerField(null=True, blank=True)
    e2i155 = models.SmallIntegerField(null=True, blank=True)
    e2i156 = models.SmallIntegerField(null=True, blank=True)
    e2i157 = models.SmallIntegerField(null=True, blank=True)
    e2i158 = models.SmallIntegerField(null=True, blank=True)
    e2i159 = models.SmallIntegerField(null=True, blank=True)
    e2i160 = models.SmallIntegerField(null=True, blank=True)
    e2i161 = models.SmallIntegerField(null=True, blank=True)
    e2i162 = models.SmallIntegerField(null=True, blank=True)
    e2i163 = models.SmallIntegerField(null=True, blank=True)
    e2i164 = models.SmallIntegerField(null=True, blank=True)
    e2i165 = models.SmallIntegerField(null=True, blank=True)
    e2i166 = models.SmallIntegerField(null=True, blank=True)
    e2i167 = models.SmallIntegerField(null=True, blank=True)
    e2i168 = models.SmallIntegerField(null=True, blank=True)
    e2i169 = models.SmallIntegerField(null=True, blank=True)
    e2i170 = models.SmallIntegerField(null=True, blank=True)
    e2i171 = models.SmallIntegerField(null=True, blank=True)
    e2i172 = models.SmallIntegerField(null=True, blank=True)
    e2i173 = models.SmallIntegerField(null=True, blank=True)
    e2i178 = models.SmallIntegerField(null=True, blank=True)
    e2i179 = models.SmallIntegerField(null=True, blank=True)
    e2i217 = models.SmallIntegerField(null=True, blank=True)
    e2i218 = models.SmallIntegerField(null=True, blank=True)
    e2i220 = models.SmallIntegerField(null=True, blank=True)
    e2i221 = models.SmallIntegerField(null=True, blank=True)
    e2i222 = models.BigIntegerField(null=True, blank=True)
    e2i223 = models.DateTimeField(null=True, blank=True)
    e2i224 = models.SmallIntegerField(null=True, blank=True)
    e2i225 = models.DateTimeField()  # NOT NULL
    e2i226 = models.BigIntegerField(null=True, blank=True)
    e2i227 = models.SmallIntegerField(null=True, blank=True)
    e2i228 = models.DateTimeField(null=True, blank=True)
    e2i229 = models.SmallIntegerField(null=True, blank=True)
    e2i230 = models.CharField(max_length=256, blank=True, default='')
    e2i231 = models.CharField(max_length=256, blank=True, default='')
    e2i232 = models.CharField(max_length=256, blank=True, default='')

    # --- E2I 2000-series ---
    e2i2000 = models.SmallIntegerField(null=True, blank=True)
    e2i2013 = models.SmallIntegerField(null=True, blank=True)
    e2i2022 = models.SmallIntegerField(null=True, blank=True)
    e2i2029 = models.SmallIntegerField(null=True, blank=True)
    e2i2033 = models.SmallIntegerField(null=True, blank=True)
    e2i2092 = models.SmallIntegerField(null=True, blank=True)
    e2i2099 = models.SmallIntegerField(null=True, blank=True)
    e2i2126 = models.SmallIntegerField(null=True, blank=True)
    e2i2134 = models.SmallIntegerField(null=True, blank=True)
    e2i2148 = models.SmallIntegerField(null=True, blank=True)
    e2i2154 = models.SmallIntegerField(null=True, blank=True)
    e2i2157 = models.SmallIntegerField(null=True, blank=True)
    e2i2165 = models.SmallIntegerField(null=True, blank=True)
    e2i2170 = models.SmallIntegerField(null=True, blank=True)
    e2i2175 = models.SmallIntegerField(null=True, blank=True)
    e2i2180 = models.SmallIntegerField(null=True, blank=True)
    e2i2188 = models.SmallIntegerField(null=True, blank=True)
    e2i2191 = models.SmallIntegerField(null=True, blank=True)
    e2i2195 = models.SmallIntegerField(null=True, blank=True)
    e2i2199 = models.SmallIntegerField(null=True, blank=True)
    e2i2203 = models.SmallIntegerField(null=True, blank=True)
    e2i2207 = models.SmallIntegerField(null=True, blank=True)
    e2i2211 = models.SmallIntegerField(null=True, blank=True)
    e2i2216 = models.SmallIntegerField(null=True, blank=True)
    e2i2222 = models.SmallIntegerField(null=True, blank=True)
    e2i2256 = models.SmallIntegerField(null=True, blank=True)
    e2i2267 = models.SmallIntegerField(null=True, blank=True)
    e2i2279 = models.SmallIntegerField(null=True, blank=True)

    # --- Extra fields ---
    max_deku_grad = models.SmallIntegerField(null=True, blank=True)
    dekubitus_wert_total = models.SmallIntegerField(null=True, blank=True)
    last_assessment = models.SmallIntegerField(null=True, blank=True)
    e3i0889 = models.CharField(max_length=256, blank=True, default='')
    case_id_alpha = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_ac_data'


class ImportLabsData(models.Model):
    """tbImportLabsData — Laboratory values with flags and reference ranges."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    gender = models.CharField(max_length=16, blank=True, default='')
    age = models.CharField(max_length=16, blank=True, default='')
    specimen_datetime = models.CharField(max_length=256, blank=True, default='')
    sodium_mmol_l = models.CharField(max_length=256, blank=True, default='')
    sodium_flag = models.CharField(max_length=256, blank=True, default='')
    sodium_ref_low = models.CharField(max_length=256, blank=True, default='')
    sodium_ref_high = models.CharField(max_length=256, blank=True, default='')
    potassium_mmol_l = models.CharField(max_length=256, blank=True, default='')
    potassium_flag = models.CharField(max_length=256, blank=True, default='')
    potassium_ref_low = models.CharField(max_length=256, blank=True, default='')
    potassium_ref_high = models.CharField(max_length=256, blank=True, default='')
    creatinine_mg_dl = models.CharField(max_length=256, blank=True, default='')
    creatinine_flag = models.CharField(max_length=256, blank=True, default='')
    creatinine_ref_low = models.CharField(max_length=256, blank=True, default='')
    creatinine_ref_high = models.CharField(max_length=256, blank=True, default='')
    egfr_ml_min_1_73m2 = models.CharField(max_length=256, blank=True, default='')
    egfr_flag = models.CharField(max_length=256, blank=True, default='')
    egfr_ref_low = models.CharField(max_length=256, blank=True, default='')
    egfr_ref_high = models.CharField(max_length=256, blank=True, default='')
    glucose_mg_dl = models.CharField(max_length=256, blank=True, default='')
    glucose_flag = models.CharField(max_length=256, blank=True, default='')
    glucose_ref_low = models.CharField(max_length=256, blank=True, default='')
    glucose_ref_high = models.CharField(max_length=256, blank=True, default='')
    hemoglobin_g_dl = models.CharField(max_length=256, blank=True, default='')
    hb_flag = models.CharField(max_length=256, blank=True, default='')
    hb_ref_low = models.CharField(max_length=256, blank=True, default='')
    hb_ref_high = models.CharField(max_length=256, blank=True, default='')
    wbc_10e9_l = models.CharField(max_length=256, blank=True, default='')
    wbc_flag = models.CharField(max_length=256, blank=True, default='')
    wbc_ref_low = models.CharField(max_length=256, blank=True, default='')
    wbc_ref_high = models.CharField(max_length=256, blank=True, default='')
    platelets_10e9_l = models.CharField(max_length=256, blank=True, default='')
    platelets_flag = models.CharField(max_length=256, blank=True, default='')
    plt_ref_low = models.CharField(max_length=256, blank=True, default='')
    plt_ref_high = models.CharField(max_length=256, blank=True, default='')
    crp_mg_l = models.CharField(max_length=256, blank=True, default='')
    crp_flag = models.CharField(max_length=256, blank=True, default='')
    crp_ref_low = models.CharField(max_length=256, blank=True, default='')
    crp_ref_high = models.CharField(max_length=256, blank=True, default='')
    alt_u_l = models.CharField(max_length=256, blank=True, default='')
    alt_flag = models.CharField(max_length=256, blank=True, default='')
    alt_ref_low = models.CharField(max_length=256, blank=True, default='')
    alt_ref_high = models.CharField(max_length=256, blank=True, default='')
    ast_u_l = models.CharField(max_length=256, blank=True, default='')
    ast_flag = models.CharField(max_length=256, blank=True, default='')
    ast_ref_low = models.CharField(max_length=256, blank=True, default='')
    ast_ref_high = models.CharField(max_length=256, blank=True, default='')
    bilirubin_mg_dl = models.CharField(max_length=256, blank=True, default='')
    bilirubin_flag = models.CharField(max_length=256, blank=True, default='')
    bili_ref_low = models.CharField(max_length=256, blank=True, default='')
    bili_ref_high = models.CharField(max_length=256, blank=True, default='')
    albumin_g_dl = models.CharField(max_length=256, blank=True, default='')
    albumin_flag = models.CharField(max_length=256, blank=True, default='')
    albumin_ref_low = models.CharField(max_length=256, blank=True, default='')
    albumin_ref_high = models.CharField(max_length=256, blank=True, default='')
    inr = models.CharField(max_length=256, blank=True, default='')
    inr_flag = models.CharField(max_length=256, blank=True, default='')
    inr_ref_low = models.CharField(max_length=256, blank=True, default='')
    inr_ref_high = models.CharField(max_length=256, blank=True, default='')
    lactate_mmol_l = models.CharField(max_length=256, blank=True, default='')
    lactate_flag = models.CharField(max_length=256, blank=True, default='')
    lactate_ref_low = models.CharField(max_length=256, blank=True, default='')
    lactate_ref_high = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_labs_data'


class ImportIcd10Data(models.Model):
    """tbImportIcd10Data — Diagnosis and procedure codes."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    ward = models.CharField(max_length=256, blank=True, default='')
    admission_date = models.CharField(max_length=256, blank=True, default='')
    discharge_date = models.CharField(max_length=256, blank=True, default='')
    length_of_stay_days = models.CharField(max_length=256, blank=True, default='')
    primary_icd10_code = models.CharField(max_length=256, blank=True, default='')
    primary_icd10_description_en = models.CharField(max_length=256, blank=True, default='')
    secondary_icd10_codes = models.CharField(max_length=256, blank=True, default='')
    secondary_icd10_descriptions_en = models.CharField(max_length=256, blank=True, default='')
    ops_codes = models.CharField(max_length=256, blank=True, default='')
    ops_descriptions_en = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_icd10_data'


class ImportDeviceMotionData(models.Model):
    """tbImportDeviceMotionData — Hourly aggregated motion/fall sensor data."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    timestamp = models.DateTimeField(null=True, blank=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    movement_index_0_100 = models.CharField(max_length=256, blank=True, default='')
    micro_movements_count = models.CharField(max_length=256, blank=True, default='')
    bed_exit_detected_0_1 = models.CharField(max_length=256, blank=True, default='')
    fall_event_0_1 = models.CharField(max_length=256, blank=True, default='')
    impact_magnitude_g = models.CharField(max_length=256, blank=True, default='')
    post_fall_immobility_minutes = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_device_motion_data'


class ImportDevice1HzMotionData(models.Model):
    """tbImportDevice1HzMotionData — Raw 1Hz accelerometer + pressure mat data."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    timestamp = models.DateTimeField(null=True, blank=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    device_id = models.CharField(max_length=256, blank=True, default='')
    bed_occupied_0_1 = models.CharField(max_length=256, blank=True, default='')
    movement_score_0_100 = models.CharField(max_length=256, blank=True, default='')
    accel_x_m_s2 = models.CharField(max_length=256, blank=True, default='')
    accel_y_m_s2 = models.CharField(max_length=256, blank=True, default='')
    accel_z_m_s2 = models.CharField(max_length=256, blank=True, default='')
    accel_magnitude_g = models.CharField(max_length=256, blank=True, default='')
    pressure_zone1_0_100 = models.CharField(max_length=256, blank=True, default='')
    pressure_zone2_0_100 = models.CharField(max_length=256, blank=True, default='')
    pressure_zone3_0_100 = models.CharField(max_length=256, blank=True, default='')
    pressure_zone4_0_100 = models.CharField(max_length=256, blank=True, default='')
    bed_exit_event_0_1 = models.CharField(max_length=256, blank=True, default='')
    bed_return_event_0_1 = models.CharField(max_length=256, blank=True, default='')
    fall_event_0_1 = models.CharField(max_length=256, blank=True, default='')
    impact_magnitude_g = models.CharField(max_length=256, blank=True, default='')
    event_id = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_device_1hz_motion_data'


class ImportMedicationInpatientData(models.Model):
    """tbImportMedicationInpatientData — Medication orders, changes, administrations."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    record_type = models.CharField(max_length=256, blank=True, default='')
    encounter_id = models.CharField(max_length=256, blank=True, default='')
    ward = models.CharField(max_length=256, blank=True, default='')
    admission_datetime = models.CharField(max_length=256, blank=True, default='')
    discharge_datetime = models.CharField(max_length=256, blank=True, default='')
    order_id = models.CharField(max_length=256, blank=True, default='')
    order_uuid = models.CharField(max_length=256, blank=True, default='')
    medication_code_atc = models.CharField(max_length=256, blank=True, default='')
    medication_name = models.CharField(max_length=256, blank=True, default='')
    route = models.CharField(max_length=256, blank=True, default='')
    dose = models.CharField(max_length=256, blank=True, default='')
    dose_unit = models.CharField(max_length=256, blank=True, default='')
    frequency = models.CharField(max_length=256, blank=True, default='')
    order_start_datetime = models.CharField(max_length=256, blank=True, default='')
    order_stop_datetime = models.CharField(max_length=256, blank=True, default='')
    is_prn_0_1 = models.CharField(max_length=256, blank=True, default='')
    indication = models.CharField(max_length=256, blank=True, default='')
    prescriber_role = models.CharField(max_length=256, blank=True, default='')
    order_status = models.CharField(max_length=256, blank=True, default='')
    administration_datetime = models.CharField(max_length=256, blank=True, default='')
    administered_dose = models.CharField(max_length=256, blank=True, default='')
    administered_unit = models.CharField(max_length=256, blank=True, default='')
    administration_status = models.CharField(max_length=256, blank=True, default='')
    note = models.CharField(max_length=256, blank=True, default='')

    class Meta:
        db_table = 'import_medication_inpatient_data'


class ImportNursingDailyReportsData(models.Model):
    """tbImportNursingDailyReportsData — Free-text nursing shift notes."""
    case_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    patient_id = models.CharField(max_length=256, blank=True, default='')
    ward = models.CharField(max_length=256, blank=True, default='')
    report_date = models.CharField(max_length=256, blank=True, default='')
    shift = models.CharField(max_length=256, blank=True, default='')
    nursing_note_free_text = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'import_nursing_daily_reports_data'


class ImportLog(models.Model):
    """Persistent log of every pipeline/harmonization run for the analytics dashboard."""
    RUN_TYPES = [
        ('pipeline', 'Error Pipeline'),
        ('verification', 'Verification'),
        ('cross_validation', 'Cross-Validation'),
        ('roundtrip', 'Round-Trip Test'),
        ('clinic_harmonization', 'Clinic Harmonization'),
        ('upload', 'File Upload'),
    ]
    run_type = models.CharField(max_length=30, choices=RUN_TYPES)
    started_at = models.DateTimeField(auto_now_add=True)
    duration_ms = models.IntegerField(default=0)
    rows_inserted = models.IntegerField(default=0)
    rows_failed = models.IntegerField(default=0)
    files_processed = models.IntegerField(default=0)
    tables_affected = models.JSONField(default=list, blank=True)
    clinic_breakdown = models.JSONField(default=dict, blank=True)
    details = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, default='ok')

    class Meta:
        db_table = 'import_log'
        ordering = ['-started_at']


class ApiKey(models.Model):
    """API keys for external read access to the harmonized database."""
    key = models.CharField(max_length=64, unique=True)
    label = models.CharField(max_length=128, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'api_key'
        ordering = ['-created_at']


class ErrorLog(models.Model):
    """Persistent log of frontend and backend errors across sessions."""
    source = models.CharField(max_length=20, default='frontend')  # 'frontend' | 'backend'
    level = models.CharField(max_length=10, default='error')       # 'error' | 'warning'
    message = models.TextField()
    detail = models.JSONField(default=dict, blank=True)
    path = models.CharField(max_length=512, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'error_log'
        ordering = ['-created_at']


class CaseClinicMap(models.Model):
    """Maps case_id + patient_id to clinic name — separate from the main data tables."""
    case_id = models.BigIntegerField(db_index=True)
    patient_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    clinic_name = models.CharField(max_length=128, db_index=True)

    class Meta:
        db_table = 'case_clinic_map'
        unique_together = [('case_id', 'clinic_name')]
        ordering = ['clinic_name', 'case_id']


class Clinic(models.Model):
    """Per-clinic registry — not in TABLE_MODEL_MAP, not exposed via /api/data/."""
    name = models.CharField(max_length=128, unique=True)
    clinic_key = models.CharField(max_length=16, unique=True, blank=True, default='')
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    total_rows = models.IntegerField(default=0)
    clean_rows = models.IntegerField(default=0)
    corrupted_rows = models.IntegerField(default=0)
    files_imported = models.IntegerField(default=0)

    class Meta:
        db_table = 'clinic'
        ordering = ['name']

    def __str__(self):
        return f'{self.clinic_key} — {self.name}'


class DataImportJob(models.Model):
    """Tracks file upload and ingestion jobs."""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    filename = models.CharField(max_length=512)
    file_type = models.CharField(max_length=10)  # csv, xlsx, pdf
    target_table = models.CharField(max_length=64, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    rows_total = models.IntegerField(default=0)
    rows_imported = models.IntegerField(default=0)
    rows_failed = models.IntegerField(default=0)
    errors = models.JSONField(default=list, blank=True)
    column_mapping = models.JSONField(default=dict, blank=True)
    uploaded_file = models.CharField(max_length=512, blank=True, default='')
    preview_data = models.JSONField(default=list, blank=True)
    detected_columns = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'data_import_job'
        ordering = ['-created_at']
