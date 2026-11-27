"""Shared figure saving: adds the source line required by roadmap 17.2 and writes to output/figures/."""

import config

SOURCE = "Source: Bloomberg; author's calculations."


def save(fig, name, dpi=150):
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.text(0.01, 0.01, SOURCE, fontsize=7, color="#555555", ha="left", va="bottom")
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(config.FIGURES / name, dpi=dpi)
