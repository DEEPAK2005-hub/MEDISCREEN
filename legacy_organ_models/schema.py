"""Organ schemas + dataset loaders. One place defines features, units, normal ranges, PDF aliases."""
import numpy as np, pandas as pd

def N(label, unit, lo, hi, *aliases):           # numeric feature with normal range
    return dict(kind="num", label=label, unit=unit, lo=lo, hi=hi, aliases=list(aliases))
def B(label, bad_msg, *aliases):                # yes/no (1 = abnormal / present)
    return dict(kind="bin", label=label, bad=bad_msg, aliases=list(aliases))
def C(label, choices, *aliases):                # coded category (manual entry only)
    return dict(kind="cat", label=label, choices=choices, aliases=list(aliases))

KIDNEY = {
 "age": N("Age","years",None,None,"age"),
 "bp": N("Blood Pressure (diastolic)","mmHg",60,80,"blood pressure","bp"),
 "sg": N("Urine Specific Gravity","",1.010,1.025,"specific gravity","sg"),
 "al": N("Urine Albumin","0-5 scale",0,0,"albumin"),
 "su": N("Urine Sugar","0-5 scale",0,0,"urine sugar","urine glucose"),
 "rbc": B("Red Blood Cells in Urine","abnormal red cells in urine","urine rbc","rbc in urine"),
 "pc": B("Pus Cells in Urine","abnormal pus cells in urine","pus cells"),
 "pcc": B("Pus Cell Clumps","pus cell clumps present","pus cell clumps"),
 "ba": B("Bacteria in Urine","bacteria present in urine","bacteria"),
 "bgr": N("Random Blood Glucose","mg/dL",70,140,"random blood glucose","blood glucose","glucose"),
 "bu": N("Blood Urea","mg/dL",7,20,"blood urea","urea"),
 "sc": N("Serum Creatinine","mg/dL",0.6,1.3,"serum creatinine","creatinine"),
 "sod": N("Sodium","mEq/L",135,145,"sodium"),
 "pot": N("Potassium","mEq/L",3.5,5.0,"potassium"),
 "hemo": N("Hemoglobin","g/dL",12,17,"hemoglobin","haemoglobin"),
 "pcv": N("Packed Cell Volume","%",36,50,"packed cell volume","pcv","hematocrit"),
 "wc": N("White Blood Cell Count","cells/cumm",4000,11000,"wbc count","white blood cell count","wbc"),
 "rc": N("Red Blood Cell Count","million/cmm",4.5,6.0,"rbc count","red blood cell count"),
 "htn": B("Hypertension","history of hypertension","hypertension"),
 "dm": B("Diabetes History","history of diabetes","diabetes mellitus"),
 "cad": B("Coronary Artery Disease","history of coronary artery disease","coronary artery disease"),
 "appet": B("Poor Appetite","poor appetite","appetite"),
 "pe": B("Pedal Edema","pedal edema present","pedal edema"),
 "ane": B("Anemia","anemia present","anemia"),
}
HEART = {
 "age": N("Age","years",None,None,"age"),
 "sex": C("Sex",{0:"Female",1:"Male"},"sex"),
 "chest_pain": C("Chest Pain Type",{1:"Typical angina",2:"Atypical angina",3:"Non-anginal pain",4:"Asymptomatic"},"chest pain type"),
 "resting_bp": N("Resting Blood Pressure","mmHg",90,120,"resting bp","resting blood pressure","blood pressure"),
 "cholesterol": N("Serum Cholesterol","mg/dL",0,200,"total cholesterol","cholesterol"),
 "fasting_sugar": B("Fasting Blood Sugar >120","fasting blood sugar above 120 mg/dL","fasting blood sugar >120"),
 "resting_ecg": C("Resting ECG",{0:"Normal",1:"ST-T abnormality",2:"LV hypertrophy"},"resting ecg"),
 "max_hr": N("Max Heart Rate","bpm",120,200,"max heart rate","maximum heart rate","thalach"),
 "exercise_angina": B("Exercise-induced Angina","chest pain during exercise","exercise angina"),
 "oldpeak": N("ST Depression (oldpeak)","mm",0,1.0,"oldpeak","st depression"),
 "st_slope": C("ST Slope",{0:"Upsloping/other",1:"Upsloping",2:"Flat",3:"Downsloping"},"st slope"),
}
DIABETES = {
 "pregnancies": N("Pregnancies","count",None,None,"pregnancies"),
 "glucose": N("Plasma Glucose","mg/dL",70,140,"plasma glucose","fasting glucose","glucose"),
 "blood_pressure": N("Diastolic Blood Pressure","mmHg",60,80,"diastolic","blood pressure","bp"),
 "skin_thickness": N("Skin Fold Thickness","mm",10,40,"skin thickness","skin fold"),
 "insulin": N("Serum Insulin","mu U/ml",16,166,"insulin"),
 "bmi": N("Body Mass Index","kg/m2",18.5,25,"bmi","body mass index"),
 "pedigree": N("Diabetes Pedigree Function","",None,None,"pedigree"),
 "age": N("Age","years",None,None,"age"),
}

# Distinctive keywords (weight 2) and generic (weight 1) for the organ router
KEYWORDS = {
 "Kidney": {2:["creatinine","blood urea","albumin","specific gravity","pus cell","pedal edema","egfr","renal"],1:["hemoglobin","sodium","potassium","urea"]},
 "Heart":  {2:["troponin","ecg","chest pain","st slope","oldpeak","angina","cholesterol","cardiac"],1:["blood pressure","heart rate"]},
 "Diabetes":{2:["hba1c","insulin","pregnancies","pedigree","skin thickness","plasma glucose"],1:["glucose","bmi","blood sugar"]},
}

def _binmap(s, mapping):
    return s.astype(str).str.strip().str.lower().map(mapping)

def load_kidney(path="data/kidney.csv"):
    df = pd.read_csv(path); df.columns = df.columns.str.strip(); df = df.drop(columns=["id"])
    for c in df.columns:
        if not pd.api.types.is_numeric_dtype(df[c]): df[c] = df[c].astype(str).str.strip().replace({"?":np.nan,"nan":np.nan,"":np.nan})
    y = df.pop("classification").str.lower().map({"ckd":1,"notckd":0})
    maps = dict(rbc={"normal":0,"abnormal":1}, pc={"normal":0,"abnormal":1}, pcc={"notpresent":0,"present":1},
                ba={"notpresent":0,"present":1}, htn={"no":0,"yes":1}, dm={"no":0,"yes":1}, cad={"no":0,"yes":1},
                appet={"good":0,"poor":1}, pe={"no":0,"yes":1}, ane={"no":0,"yes":1})
    for c,m in maps.items(): df[c] = _binmap(df[c], m)
    X = df.apply(pd.to_numeric, errors="coerce").astype("float64")[list(KIDNEY)]
    return X, y.astype(int)

def load_heart(path="data/heart.csv"):
    df = pd.read_csv(path, index_col=0)
    df = df.rename(columns={"chest pain type":"chest_pain","resting bps":"resting_bp","fasting blood sugar":"fasting_sugar",
        "resting ecg":"resting_ecg","max heart rate":"max_hr","exercise angina":"exercise_angina","ST slope":"st_slope"})
    df = df.drop_duplicates()
    y = df.pop("target"); return df[list(HEART)].astype("float64"), y.astype(int)

def load_diabetes(path="data/diabetes.csv"):
    cols = ["pregnancies","glucose","blood_pressure","skin_thickness","insulin","bmi","pedigree","age","outcome"]
    df = pd.read_csv(path, header=None, names=cols)
    for c in ["glucose","blood_pressure","skin_thickness","insulin","bmi"]:   # physiologically impossible zeros = missing
        df[c] = df[c].replace(0, np.nan)
    y = df.pop("outcome"); return df.astype("float64"), y.astype(int)

ORGANS = {
 "Kidney":  dict(title="Kidney Disease (CKD)", schema=KIDNEY,  loader=load_kidney,  data="Kidney: UCI CKD dataset (400 patients)"),
 "Heart":   dict(title="Heart Disease",        schema=HEART,   loader=load_heart,   data="Heart: combined heart-disease dataset (1,048 patients)"),
 "Diabetes":dict(title="Diabetes",             schema=DIABETES,loader=load_diabetes,data="Diabetes: Pima Indians dataset (767 patients)"),
}
