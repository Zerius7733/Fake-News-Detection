"""Backend loading boundary for the checksum-pinned research explanation engine.

Keep feature calculations in research.explain so CLI and HTTP inference share
the same implementation. Loading never trains or reads the dataset corpus.
"""

from research.explain import DISPLAY, EXPLANATION_VERSION, FrozenTextExplainer, install_dataset_guard


def load_explainer(settings):
    install_dataset_guard(settings.repository_root)
    return FrozenTextExplainer(settings.repository_root, settings.repository_root / settings.explanation_config)
