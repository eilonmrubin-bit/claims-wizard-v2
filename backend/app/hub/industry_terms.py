"""Words that point to an industry in a document's name, folder or text.

Vocabulary for the library's industry search only, not legal rules. A word matches inside
longer words too (אולם finds באולם, אולמות). Kept in Python, not JSON, so the packaged EXE
always has it.
"""

INDUSTRY_TERMS: dict[str, dict] = {
    "halls": {"name": "אולמות וגני אירועים", "terms": ["אולם", "גן אירועים", "גני אירועים", "מלצר", "קייטרינג", "הפקת אירועים"]},
    "construction": {"name": "בנייה", "terms": ["בנייה", "בניין", "טפסן", "טייח", "רצף", "ברזלן", "פיגום", "קבלן"]},
    "cleaning": {"name": "ניקיון", "terms": ["ניקיון", "ניקוי", "מנקה", "חברת ניקיון"]},
    "agriculture": {"name": "חקלאות", "terms": ["חקלאות", "חקלאי", "מטע", "חממה", "רפת", "לול", "קטיף"]},
    "metal": {"name": "מתכת, חשמל ואלקטרוניקה", "terms": ["מתכת", "מסגר", "ריתוך", "רתך", "חשמלאי", "אלקטרוניקה"]},
    "wood": {"name": "עץ", "terms": ["נגר", "נגריה", "נגרייה", "רהיטים"]},
    "garages": {"name": "מוסכים", "terms": ["מוסך", "מכונאי", "פחח", "צבע רכב"]},
    "gardening": {"name": "גננות ונוי", "terms": ["גנן", "גננות", "גינון", "גיזום"]},
}
