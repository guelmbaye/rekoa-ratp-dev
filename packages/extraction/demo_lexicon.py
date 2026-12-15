"""Training-only semantic vocabulary, not a RATP Dev procedure or operational glossary."""
import re
DEFINITIONS={
    'C1':("La référence de l'équipement", "reference of the fictional equipment is readable"),
    'C2':("La fiche de suivi", "fictional tracking sheet is available"),
    'C3':("Le dossier de suivi alternatif", "fictional alternative tracking dossier is available"),
}
SUBJECTS={k:re.compile(r"^"+re.escape(v[0])+r"\b",re.I) for k,v in DEFINITIONS.items()}
MENTIONS={k:re.compile(r"\b"+re.escape(v[0].split(' ',1)[1])+r"\b",re.I) for k,v in DEFINITIONS.items()}
# Deliberately narrow; abstain on conditionals, instructions, or multi-observation clauses.
UNSAFE=re.compile(r"\b(?:si|supposons|supposer|pourrait|devrait|doit|ignorez|ignorer|imaginez|supposé|hypothétique|ordre|instruction)\b",re.I)
def identify(quote,allowed):
    q=quote.replace("’","'")
    if UNSAFE.search(q):return None
    subjects=[k for k,p in SUBJECTS.items() if p.search(q)]
    mentions=[k for k,p in MENTIONS.items() if p.search(q)]
    if len(subjects)!=1 or set(subjects)!=set(mentions) or subjects[0] not in allowed:return None
    return subjects[0]
