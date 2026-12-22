import re
import unicodedata


def normalize_text(value: str) -> str:
    """Remove acentos, espaços extras e converte para minúsculas para comparação flexível."""
    normalized = unicodedata.normalize("NFKD", value.strip())
    without_accents = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return " ".join(without_accents.lower().split())


def validate_and_format_cpf(raw_cpf: str) -> str:
    """Valida os 11 dígitos e dígitos verificadores do CPF e formata como 000.000.000-00."""
    digits = re.sub(r"\D", "", raw_cpf)

    if len(digits) != 11 or digits == digits[0] * 11:
        raise ValueError("CPF inválido: informe 11 dígitos válidos.")

    for check_pos in (9, 10):
        total = sum(int(digits[i]) * (check_pos + 1 - i) for i in range(check_pos))
        expected = (total * 10) % 11
        expected = 0 if expected == 10 else expected
        if int(digits[check_pos]) != expected:
            raise ValueError("CPF inválido: dígitos verificadores não conferem.")

    return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"
