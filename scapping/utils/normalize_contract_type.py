import re

def normalize_contract_type(raw_contract_type):
    """
    Normalise tous les types de contrats vers les codes standards.
    """
    if not raw_contract_type or not isinstance(raw_contract_type, str):
        return None

    txt = raw_contract_type.upper()
    txt = txt.replace("À", "A").replace("É", "E").replace("È", "E")
    txt = txt.replace("-", " ").replace("’", " ").replace("'", " ")

    # Listes de motifs par type
    patterns = [
        (r"(CDI|INDETERMINEE?|A DUREE INDETERMINEE|PERMANENT)", "CDI"),
        (r"(CDD|DETERMINEE?|A DUREE DETERMINEE|FIXED ?TERM)", "CDD"),
        (r"STAGE|INTERNSHIP", "STAGE"),
        (r"APPRENTI|APPRENTISSAGE", "APPRENTISSAGE"),
        (r"ALTERNANT|ALTERNANCE", "ALTERNANCE"),
        (r"INTERIM|MISSION|TEMPORAIRE|INTERIMAIRE|TEMPORARY", "INTERIM"),
        (r"FREELANCE|INDEPENDANT(E)?|LIBERAL(E)?|PROFESSION LIBERALE|AUTOENTREPRENEUR|PORTAGE|CONSULTANT|NON SALARIE(E)?", "FREELANCE"),
        (r"SERVICE ?CIVIQUE", "SERVICE CIVIQUE"),
        (r"SAISON(NIER|NIERE)?", "SAISONNIER"),
        (r"BENEVOLE|BENEVOLAT|VOLONTAIRE|VOLONTARIAT", "BENEVOLAT"),
        (r"PROFESSIONNALISATION|PROFESSIONNEL", "PROFESSIONNALISATION"),
        (r"CTT", "CTT"),
    ]

    for regex, code in patterns:
        if re.search(regex, txt):
            return code

    # S'il ne matche rien, retourne None (ou version brute très propre)
    # Parfois, il vaut mieux retourner None si aucun vrai type n’est reconnu.
    return None