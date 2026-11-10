"""Shared style for the thesis figures (print, light surface)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SURFACE = "#ffffff"

ALGS = ["RSA", "ECDSA", "Falcon-512", "Falcon-1024", "ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]
# Fixed categorical order (validated: scripts/validate_palette.js, light, surface #ffffff)
COLOR = {
    "RSA": "#2a78d6",
    "ECDSA": "#eb6834",
    "Falcon-512": "#1baf7a",
    "Falcon-1024": "#eda100",
    "ML-DSA-44": "#e87ba4",
    "ML-DSA-65": "#008300",
    "ML-DSA-87": "#6250d6",
}
# Secondary encoding (print / grayscale / CVD)
MARKER = {
    "RSA": "o",
    "ECDSA": "s",
    "Falcon-512": "^",
    "Falcon-1024": "v",
    "ML-DSA-44": "D",
    "ML-DSA-65": "P",
    "ML-DSA-87": "X",
}
LABEL = {
    "RSA": "RSA-2048",
    "ECDSA": "ECDSA (secp256k1)",
    "Falcon-512": "Falcon-512",
    "Falcon-1024": "Falcon-1024",
    "ML-DSA-44": "ML-DSA-44",
    "ML-DSA-65": "ML-DSA-65",
    "ML-DSA-87": "ML-DSA-87",
}
SERIES1 = "#2a78d6"  # single-series bars
RESID = "#c3c2b7"    # neutral "other/residual" component

CM = 1 / 2.54
TEXTWIDTH = 15.5 * CM


def setup():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8.5,
        "axes.titlesize": 9,
        "axes.labelsize": 8.5,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.6,
        "axes.labelcolor": INK2,
        "axes.titlecolor": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK2,
        "ytick.labelcolor": INK2,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "grid.linestyle": "-",
        "axes.axisbelow": True,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "legend.frameon": False,
        "pdf.fonttype": 42,
        "lines.linewidth": 1.5,
        "lines.markersize": 4.5,
        "lines.markeredgewidth": 0.8,
    })


def br(x, nd=0):
    """Format a number pt-BR style: thousands '.', decimal ','."""
    s = f"{x:,.{nd}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def br_formatter(nd=0):
    return FuncFormatter(lambda v, _: br(v, nd))


def save(fig, name, outdir, prevdir):
    fig.savefig(f"{outdir}/{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    fig.savefig(f"{prevdir}/{name}.png", dpi=170, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
