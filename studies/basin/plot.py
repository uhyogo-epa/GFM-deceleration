"""Plot the manuscript basin section and fault trajectories."""
import argparse
from pathlib import Path
import tomllib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MultipleLocator
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUTCOMES = {
    "recovery": ("#c3dfed", "Recovery"),
    "negative_running": ("#f7d1ad", "Negative running"),
    "positive_running": ("#d6c8e6", "Positive running"),
    "unresolved": ("#d9d9d9", "Unresolved"),
    "numerical_failure": ("#efb4b4", "Numerical failure"),
}
COLORS = ["#006c79", "#962644"]
FAULT_COLOR = "#545354"
PAPER_SIZE_MM = (89, 49)
PAPER_STROKE_SCALE = 0.68


def basin(ax, points):
    """Color each cell by its own center simulation, with no triangulation/interpolation."""
    if points.empty or points.duplicated(["angle_index", "frequency_index"]).any():
        raise ValueError("Section must contain distinct grid cells")
    unknown = set(points.classification) - OUTCOMES.keys()
    if unknown:
        raise ValueError(f"Unknown classifications: {sorted(unknown)}")
    bounds = points[["angle_lower_rad", "angle_upper_rad", "frequency_lower_hz", "frequency_upper_hz"]].to_numpy()
    if not np.isfinite(bounds).all() or (bounds[:, 0] >= bounds[:, 1]).any() or (bounds[:, 2] >= bounds[:, 3]).any():
        raise ValueError("Invalid cell bounds")
    vertices = [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)] for x0, x1, y0, y1 in bounds]
    colors = [OUTCOMES[label][0] for label in points.classification]
    ax.add_collection(PolyCollection(vertices, facecolors=colors, edgecolors="none",
                                    antialiaseds=False, rasterized=True))


def add_direction_arrows(ax, part, color, fractions, span, linestyle, view):
    x, y = part.theta_rad.to_numpy(), part.df_Hz.to_numpy()
    x_min, x_max, y_min, y_max = view
    visible = (x_min <= x) & (x <= x_max) & (y_min <= y) & (y <= y_max)
    visible_indices = np.flatnonzero(visible)
    if not len(visible_indices):
        return

    first = visible_indices[0]
    exits = np.flatnonzero(~visible[first:])
    stop = first + exits[0] if len(exits) else len(x)
    x, y = x[first:stop], y[first:stop]
    lengths = np.hypot(np.diff(x) / (x_max - x_min), np.diff(y) / (y_max - y_min))
    arc = np.r_[0.0, np.cumsum(lengths)]
    if arc[-1] <= 0:
        return

    for fraction in fractions:
        middle = fraction * arc[-1]
        half = min(span / 2, 0.85 * min(middle, arc[-1] - middle))
        start, end = middle - half, middle + half
        ax.annotate(
            "", xy=(np.interp(end, arc, x), np.interp(end, arc, y)),
            xytext=(np.interp(start, arc, x), np.interp(start, arc, y)),
            arrowprops={
                "arrowstyle": "-|>", "color": color, "lw": PAPER_STROKE_SCALE,
                "mutation_scale": 11 * PAPER_STROKE_SCALE, "shrinkA": 0, "shrinkB": 0,
                "linestyle": "-" if linestyle == "-" else (0, (1, 5)),
            },
            zorder=6,
        )


def draw_paper(points, roots, traces, view, output):
    plt.rcParams.update({
        "font.size": 9 * 0.78, "pdf.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
    })
    fig, ax = plt.subplots(figsize=tuple(size / 25.4 for size in PAPER_SIZE_MM))
    fig.subplots_adjust(left=.178, right=.986, bottom=.209, top=.955)
    ax.xaxis.set_major_locator(MultipleLocator(.5))
    ax.yaxis.set_major_locator(MultipleLocator(.1))
    ax.tick_params(length=2.2, pad=1.7, width=.55)
    for spine in ax.spines.values():
        spine.set_linewidth(.6)
    basin(ax, points)
    ax.set(xlim=view[:2], ylim=view[2:],
           xlabel="Mean internal angle relative to Bus 6 [rad]",
           ylabel="Mean frequency deviation [Hz]")
    ax.grid(alpha=.18, color="#505051", linewidth=.8 * PAPER_STROKE_SCALE)

    for stage, marker, color, size in (
        ("pre", "s", "#292620", 44), ("post", "*", "#ffd859", 118)
    ):
        root = roots.loc[stage]
        ax.scatter(root.angle_rad, root.frequency_deviation_hz, marker=marker,
                   s=size * PAPER_STROKE_SCALE**2, facecolor=color,
                   edgecolor="white" if stage == "pre" else "#292620",
                   linewidth=.8 * PAPER_STROKE_SCALE, zorder=8)

    long_duration, short_duration = sorted(traces, reverse=True)
    colors = dict(zip((long_duration, short_duration), COLORS, strict=True))
    short_trace, long_trace = traces[short_duration], traces[long_duration]
    common = short_trace.loc[short_trace.stage.eq("fault")]
    extended = long_trace.loc[
        long_trace.stage.eq("fault") & long_trace.t_post_s.ge(short_duration - long_duration - 1e-10)
    ]
    for part, color, fractions, span in (
        (common, FAULT_COLOR, (.50,), .038),
        (extended, colors[long_duration], (.29, .70), .048),
    ):
        ax.plot(part.theta_rad, part.df_Hz, color=color, ls="--", lw=1.7 * PAPER_STROKE_SCALE, zorder=4)
        add_direction_arrows(ax, part, color, fractions, span, "--", view)

    for duration in (long_duration, short_duration):
        trace = traces[duration]
        part = trace.loc[trace.stage.eq("post") & trace.t_post_s.le(30.0)]
        color = colors[duration]
        ax.plot(part.theta_rad, part.df_Hz, color=color, lw=1.7 * PAPER_STROKE_SCALE, zorder=4)
        clearing = part.iloc[0]
        ax.scatter(clearing.theta_rad, clearing.df_Hz, s=34 * PAPER_STROKE_SCALE**2,
                   marker="o", facecolor="white", edgecolor=color,
                   linewidth=1.25 * PAPER_STROKE_SCALE, zorder=7)

        if duration == short_duration:
            fractions, anchor, label_offset = (.20, .51, .82), -.90, -13
        else:
            fractions, anchor = (.28, .68), -1.24
            label_offset = 25 if duration in (.3, .4) else 19
        add_direction_arrows(ax, part, color, fractions, .052, "-", view)

        shown = part.loc[part.theta_rad.between(*view[:2]) & part.df_Hz.between(*view[2:])]
        if not shown.empty:
            label = shown.loc[(shown.theta_rad - anchor).abs().idxmin()]
            ax.annotate(rf"$T_\mathrm{{f}}={duration:.2f}\,\mathrm{{s}}$",
                        xy=(label.theta_rad, label.df_Hz), xytext=(0, label_offset * .44),
                        textcoords="offset points", ha="center", va="center",
                        color=color, fontsize=9 * .78, zorder=7)

    classes = set(points.classification)
    handles = [Patch(facecolor=color, label=label)
               for name, (color, label) in OUTCOMES.items() if name in classes]
    handles += [
        Line2D([], [], color="#555555", lw=1.15, ls=(0, (1.5, .75)), label="Fault-on path"),
        Line2D([], [], color="#555555", label="Post-fault path"),
        Line2D([], [], marker="s", ls="", color="#292620", label="Pre-fault equilibrium"),
        Line2D([], [], marker="*", ls="", mfc="#ffd859", mec="#292620",
               ms=10 * PAPER_STROKE_SCALE, label="Post-fault equilibrium"),
    ]
    legend = ax.legend(
        handles=handles, ncol=3, loc="lower center", frameon=True, facecolor="white",
        framealpha=1, edgecolor="#d7d5d2", bbox_to_anchor=(.5, .015), fontsize=6.1,
        markerscale=PAPER_STROKE_SCALE, handlelength=1.15, handletextpad=.4,
        columnspacing=.55, labelspacing=.3, borderpad=.22,
    )
    fig.canvas.draw()
    box = legend.get_window_extent(fig.canvas.get_renderer())
    if not (ax.bbox.x0 <= box.x0 and box.x1 <= ax.bbox.x1):
        raise ValueError("The legend does not fit within the single-column layout")
    for extension in ("png", "pdf", "svg"):
        fig.savefig(f"{output}.{extension}", dpi=600)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    # Accept the previously documented manuscript command.
    parser.add_argument("--preset", choices=("paper",), help=argparse.SUPPRESS)
    parser.add_argument("--case", default="vsm")
    parser.add_argument("--data", type=Path, help="Directory containing the data files or case folders")
    parser.add_argument("--figures", type=Path, default=HERE/"figures")
    args = parser.parse_args()
    data = args.data or HERE/"data"
    directory = data if (data/"run_record.toml").is_file() else data/args.case
    summary = directory/"trajectories.csv"
    required = [directory/name for name in ("section.csv", "roots.csv", "run_record.toml")]
    if any(not path.is_file() for path in (*required, summary)):
        parser.error("Missing grid or trajectory data. See the study README for the manuscript calculation command.")
    with required[2].open("rb") as stream:
        record = tomllib.load(stream)
    if record["case"]["case"] != args.case:
        parser.error(f"Case {args.case!r} does not match the saved data in {directory}.")
    points, roots = [pd.read_csv(path) for path in required[:2]]
    settings = record["options"]["effective_settings"]
    grid = settings["grid"]
    view = (grid["angle_min_rad"], grid["angle_max_rad"], grid["frequency_min_hz"], grid["frequency_max_hz"])
    nx, ny = grid["angle_cells"], grid["frequency_cells"]
    expected = nx * ny
    print(f"Grid: {len(points)}/{expected} cells; outcomes: {points.classification.value_counts().to_dict()}")
    if (len(points) != expected or not points.angle_index.between(1, nx).all()
            or not points.frequency_index.between(1, ny).all()):
        raise ValueError(f"Expected a complete {nx} × {ny} grid")
    if not points.retcode.eq("Success").all():
        raise ValueError("The section contains failed simulations")

    traces = []
    for row in pd.read_csv(summary).sort_values("duration_s", ascending=False).itertuples():
        if row.retcode != "Success":
            raise ValueError(f"Failed fault trajectory: {row.filename}")
        frame = pd.read_csv(directory/row.filename)
        if set(frame.stage) != {"fault", "post"}:
            raise ValueError(f"Incomplete fault trajectory: {row.filename}")
        traces.append(frame)

    destination = args.figures.resolve()
    protected = (HERE/"data", data)
    if any(destination.is_relative_to(path.resolve()) for path in protected):
        raise ValueError("Figure output cannot replace numerical data")

    name = "vsm_basin" if args.case == "vsm" else f"basin_{args.case}"
    durations = sorted(settings["fault_durations_s"], reverse=True)
    plotted_durations = [float(frame.iloc[0].duration_s) for frame in traces]
    if (len(durations) != 2 or len(set(durations)) != 2 or len(traces) != 2
            or not np.allclose(durations, plotted_durations, rtol=0, atol=1e-9)):
        raise ValueError("The paper plot requires two successful trajectories with the configured durations")
    if len({float(frame.iloc[0].fault_G_pu) for frame in traces}) != 1:
        raise ValueError("The two trajectories must use the same fault conductance")
    traces_by_duration = dict(zip(durations, traces, strict=True))
    paper_view = (*view[:2], max(view[2], -.50), view[3])
    destination.mkdir(parents=True, exist_ok=True)
    draw_paper(points, roots.set_index("stage"), traces_by_duration, paper_view,
               destination/f"{name}_fault_duration")


if __name__ == "__main__":
    main()
