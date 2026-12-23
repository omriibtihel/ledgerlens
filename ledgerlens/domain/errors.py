"""Erreurs du domaine, traduites en réponses claires par l'API et par l'agent."""


class LedgerLensError(Exception):
    """Erreur attendue, dont le message peut être montré tel quel à l'utilisateur."""


class UnknownCompany(LedgerLensError):
    def __init__(self, name: str):
        super().__init__(f"société inconnue : {name}")
        self.name = name


class UnknownMetric(LedgerLensError):
    def __init__(self, name: str, available: list[str]):
        super().__init__(f"indicateur inconnu : {name}")
        self.name = name
        self.available = available


class DataNotFound(LedgerLensError):
    """Le chiffre demandé n'a pas été publié, pas été ingéré ou pas été lu de façon fiable."""


class ConfigurationError(LedgerLensError):
    """Réglage manquant ou invalide (clé API, URL de base...)."""
