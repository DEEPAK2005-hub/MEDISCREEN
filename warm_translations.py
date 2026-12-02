"""Save translations of MediScreen's built-in health text on this computer, so translated pages also work with NO internet (for example in a viewing room).
Run it ONCE while you are online:      python warm_translations.py hi kn
(codes: hi Hindi, kn Kannada, te Telugu, ta Tamil, ml Malayalam, mr Marathi, bn Bengali ...). It can take a few minutes per language and can be stopped and run again: it skips what is saved.
Text that the AI writes for YOUR report is saved automatically the first time you view it in a language."""
import sys, json, os, re, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deep_translator import GoogleTranslator
CACHE = os.environ.get("MEDISCREEN_TR_CACHE", "data/translations_cache.json")

def collect():
    import guide, care, meds, report_reader as RR
    out = []
    def walk(x):
        if isinstance(x, str):
            if len(x) > 3 and any(c.isalpha() for c in x): out.append(x)
        elif isinstance(x, dict):
            for k, v in x.items():
                if k not in ("kw", "rx", "video", "level", "key", "aliases", "ingredients", "cat"): walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x: walk(v)
    walk(guide.TOPICS); walk(care.GUIDE); walk(list(care.HEAD.values())); walk(meds.KB); walk([d[2:] for d in RR.D]); walk([meds.SAMPLE_RX])
    walk(["What you can do", "See a doctor promptly if", "Which doctor", "Self-care and traditional options", "Watch and learn", "Get emergency help now", "See a doctor soon", "Usually manageable at home", "General information"])
    return list(dict.fromkeys(out))

def load():
    try:
        with open(CACHE, encoding="utf8") as f: return json.load(f)
    except Exception: return {}

def save(d):
    os.makedirs(os.path.dirname(CACHE) or ".", exist_ok=True)
    with open(CACHE + ".tmp", "w", encoding="utf8") as f: json.dump(d, f, ensure_ascii=False)
    os.replace(CACHE + ".tmp", CACHE)

if __name__ == "__main__":
    codes = sys.argv[1:] or ["hi", "kn"]; strings = collect(); print(f"{len(strings)} texts to save for: {', '.join(codes)}")
    for code in codes:
        data = load(); cur = data.setdefault(code, {}); todo = [s for s in strings if s not in cur]; g = GoogleTranslator(source="en", target=code); fails = 0
        print(f"[{code}] {len(cur)} already saved, {len(todo)} to do")
        for i, s in enumerate(todo, 1):
            try: cur[s] = g.translate(s) or s; fails = 0
            except Exception as e:
                fails += 1; print("   could not translate one text:", type(e).__name__)
                if fails >= 5: print("   Too many failures. Check your internet connection and run again."); break
                time.sleep(1.5); continue
            if i % 25 == 0: save(data); print(f"   {i}/{len(todo)}")
        save(data); print(f"[{code}] saved.")
    print("Done. Translations are stored in", CACHE)
