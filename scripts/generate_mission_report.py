"""RED HORIZON V6 — Automated Scientific Mission Physics & Telemetry Dossier (PDF).
Generates dark-minimalist IMAX engineering plots directly from the Rust 240Hz RK4 cache."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

DARK_BG = "#080B12"
PANEL_BG = "#0F1522"
GRID_COL = "#1E2A3F"
TEXT_COL = "#E8F0FF"
CYAN = "#2DD7FF"
AMBER = "#FF9B23"
CRIMSON = "#FF4238"
EMERALD = "#34EB91"

def _style_ax(ax, title, xlabel, ylabel):
    ax.set_facecolor(PANEL_BG)
    ax.set_title(title, color=TEXT_COL, fontsize=11, fontweight="bold", pad=10)
    ax.set_xlabel(xlabel, color="#9FB3CE", fontsize=9)
    ax.set_ylabel(ylabel, color="#9FB3CE", fontsize=9)
    ax.tick_params(colors="#9FB3CE", labelsize=8)
    ax.grid(True, color=GRID_COL, linestyle="--", linewidth=0.6, alpha=0.8)
    for sp in ax.spines.values():
        sp.set_color("#253550")

def generate_pdf_dossier(sim_path: Path, out_pdf: Path):
    with open(sim_path, "r", encoding="utf-8") as fp:
        sim = json.load(fp)

    ch = sim["chapter"]
    title = sim["chapter_title"]
    frames = sim["frames"]

    t = np.array([f["local_frame"] / sim["fps"] for f in frames])
    alt_km = np.array([f["altitude_m"] / 1000.0 for f in frames])
    vel_kms = np.array([f["velocity_ms"] / 1000.0 for f in frames])
    mach = np.array([f["mach"] for f in frames])
    g_load = np.array([f["g_load"] for f in frames])
    q_kpa = np.array([f["dynamic_pressure_pa"] / 1000.0 for f in frames])
    qdot_mw = np.array([f["heat_flux_w_m2"] / 1e6 for f in frames])
    stag_k = np.array([f["stagnation_temp_k"] for f in frames])
    wake_k = np.array([f["wake_temp_k"] for f in frames])
    thrust_pct = np.array([f["thrust_norm"] * 100.0 for f in frames])

    with PdfPages(out_pdf) as pdf:
        # =====================================================================
        # PAGE 1: Executive Flight Telemetry & Aerothermodynamic Audit
        # =====================================================================
        fig = plt.figure(figsize=(11.69, 8.27), facecolor=DARK_BG)
        fig.suptitle(
            f"RED HORIZON // ARES-IX SCIENTIFIC PHYSICS DOSSIER — {title}",
            color=TEXT_COL, fontsize=13.5, fontweight="bold", y=0.96
        )
        fig.text(
            0.5, 0.923,
            f"240 Hz RK4 Integrator  |  Sutton-Graves CO2 + Tauber-Sutton Radiative Heating  |  "
            f"Peak Mach: {mach.max():.2f}  |  Peak TPS: {stag_k.max():.0f} K  |  Peak G: {g_load.max():.2f} G",
            color=CYAN, fontsize=9.2, ha="center"
        )

        gs = fig.add_gridspec(2, 2, left=0.07, right=0.96, top=0.86, bottom=0.09, wspace=0.26, hspace=0.34)

        # Panel 1: Altitude & Velocity
        ax1 = fig.add_subplot(gs[0, 0])
        _style_ax(ax1, "Trajectory Kinematics: Altitude & Velocity", "Chapter Time (s)", "Altitude (km)")
        ax1.plot(t, alt_km, color=CYAN, lw=2.0, label="Altitude (km)")
        ax1_r = ax1.twinx()
        ax1_r.plot(t, vel_kms, color=AMBER, lw=1.8, ls="--", label="Velocity (km/s)")
        ax1_r.set_ylabel("Velocity (km/s)", color=AMBER, fontsize=9)
        ax1_r.tick_params(axis="y", colors=AMBER, labelsize=8)
        for sp in ax1_r.spines.values():
            sp.set_color("#253550")
        ax1.legend(loc="upper left", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8)

        # Panel 2: Aerothermodynamic TPS Temperature & Convective/Radiative Heat Flux
        ax2 = fig.add_subplot(gs[0, 1])
        _style_ax(ax2, "TPS Blackbody Stagnation & Wake Temperature", "Chapter Time (s)", "Temperature (K)")
        ax2.plot(t, stag_k, color=CRIMSON, lw=2.1, label="Stagnation TPS (K)")
        ax2.plot(t, wake_k, color=AMBER, lw=1.6, ls=":", label="Leeward Wake (K)")
        ax2.fill_between(t, wake_k, stag_k, color=CRIMSON, alpha=0.14)
        ax2_r = ax2.twinx()
        ax2_r.plot(t, qdot_mw, color=EMERALD, lw=1.4, alpha=0.85, label="Heat Flux (MW/m²)")
        ax2_r.set_ylabel("Heat Flux (MW/m²)", color=EMERALD, fontsize=9)
        ax2_r.tick_params(axis="y", colors=EMERALD, labelsize=8)
        for sp in ax2_r.spines.values():
            sp.set_color("#253550")
        ax2.legend(loc="upper right", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8)

        # Panel 3: Structural G-Load & Dynamic Pressure q
        ax3 = fig.add_subplot(gs[1, 0])
        _style_ax(ax3, "Aerodynamic Load: G-Force & Dynamic Pressure", "Chapter Time (s)", "Axial / Drag Load (G)")
        ax3.plot(t, g_load, color=EMERALD, lw=2.0, label="Crew G-Load (G)")
        ax3_r = ax3.twinx()
        ax3_r.plot(t, q_kpa, color=CYAN, lw=1.6, ls="-.", label="Dynamic Pressure q (kPa)")
        ax3_r.set_ylabel("Dynamic Pressure q (kPa)", color=CYAN, fontsize=9)
        ax3_r.tick_params(axis="y", colors=CYAN, labelsize=8)
        for sp in ax3_r.spines.values():
            sp.set_color("#253550")
        ax3.legend(loc="upper left", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8)

        # Panel 4: Propulsion Throttle & Mach Number Profile
        ax4 = fig.add_subplot(gs[1, 1])
        _style_ax(ax4, "6-Raptor Methalox Throttle & Mach Regime", "Chapter Time (s)", "Throttle (%)")
        ax4.fill_between(t, 0, thrust_pct, color=CYAN, alpha=0.22)
        ax4.plot(t, thrust_pct, color=CYAN, lw=2.0, label="Engine Throttle (%)")
        ax4.set_ylim(-4, 108)
        ax4_r = ax4.twinx()
        ax4_r.plot(t, mach, color=CRIMSON, lw=1.8, label="Mach Number")
        ax4_r.set_ylabel("Mach Number", color=CRIMSON, fontsize=9)
        ax4_r.tick_params(axis="y", colors=CRIMSON, labelsize=8)
        for sp in ax4_r.spines.values():
            sp.set_color("#253550")
        ax4.legend(loc="upper right", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8)

        pdf.savefig(fig, facecolor=DARK_BG)
        plt.close(fig)


        # =====================================================================
        # PAGE 2 (Chapter 2 Special): 4-Body Heliocentric Transfer Orbit & Comms Delay
        # =====================================================================
        track = sim.get("orbital_track", [])
        if track:
            sx = np.array([p["ship_xy_au"][0] for p in track])
            sy = np.array([p["ship_xy_au"][1] for p in track])
            ex = np.array([p["earth_xy_au"][0] for p in track])
            ey = np.array([p["earth_xy_au"][1] for p in track])
            mx = np.array([p["mars_xy_au"][0] for p in track])
            my = np.array([p["mars_xy_au"][1] for p in track])
            days = np.array([p["day"] for p in track])
            c_min = np.array([p["comms_delay_min"] for p in track])
            irr = np.array([p["solar_irradiance_w_m2"] for p in track])

            fig_o = plt.figure(figsize=(11.69, 8.27), facecolor=DARK_BG)
            fig_o.suptitle(
                "CHAPTER 2: 4-BODY HELIOCENTRIC TRANSFER ORBIT (SUN + EARTH + MARS + ARES-IX)",
                color=TEXT_COL, fontsize=13.5, fontweight="bold", y=0.95
            )
            gso = fig_o.add_gridspec(1, 2, left=0.07, right=0.95, top=0.86, bottom=0.11, wspace=0.25)

            ax_o = fig_o.add_subplot(gso[0, 0])
            _style_ax(ax_o, "Ecliptic Plane Heliocentric Trajectory (AU)", "X (AU)", "Y (AU)")
            ang = np.linspace(0, 2 * np.pi, 240)
            ax_o.plot(np.cos(ang), np.sin(ang), color=CYAN, alpha=0.3, lw=1.0, ls="--", label="Earth Orbit (1.00 AU)")
            ax_o.plot(1.524 * np.cos(ang), 1.524 * np.sin(ang), color=CRIMSON, alpha=0.35, lw=1.0, ls="--", label="Mars Orbit (1.524 AU)")
            ax_o.plot(sx, sy, color=EMERALD, lw=2.2, label="ARES-IX 4-Body RK4 Path")
            ax_o.scatter([0], [0], s=140, color=AMBER, zorder=5, label="Sun")
            ax_o.scatter([ex[0]], [ey[0]], s=55, color=CYAN, zorder=5)
            ax_o.scatter([mx[-1]], [my[-1]], s=65, color=CRIMSON, zorder=5)
            ax_o.set_aspect("equal", adjustable="box")
            ax_o.legend(loc="lower left", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8)

            ax_c = fig_o.add_subplot(gso[0, 1])
            _style_ax(ax_c, "One-Way Light-Time Comms Delay & Solar Irradiance", "Transit Day", "One-Way Light Time (min)")
            ax_c.plot(days, c_min, color=CYAN, lw=2.2, label="Comms Delay (min)")
            ax_c2 = ax_c.twinx()
            ax_c2.plot(days, irr, color=AMBER, lw=1.9, ls="--", label="Solar Irradiance (W/m²)")
            ax_c2.set_ylabel("Solar Irradiance (W/m²)", color=AMBER, fontsize=9)
            ax_c2.tick_params(axis="y", colors=AMBER, labelsize=8)
            for sp in ax_c2.spines.values():
                sp.set_color("#253550")
            ax_c.legend(loc="upper left", facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8.5)

            pdf.savefig(fig_o, facecolor=DARK_BG)
            plt.close(fig_o)

        # =====================================================================
        # PAGE 2 (Chapter 5 Special): Ballistic Regolith Plume & Mission Audit
        # =====================================================================
        reg = sim.get("regolith_cloud", [])
        if reg:
            # Find peak touchdown ejecta frame (local_frame ~ 1320)
            best_f = max(reg, key=lambda item: len(item["particles"]))
            pts = np.array(best_f["particles"], dtype=np.float32)
            if len(pts) > 0:
                fig2 = plt.figure(figsize=(11.69, 8.27), facecolor=DARK_BG)
                fig2.suptitle(
                    f"CHAPTER 5 BALLISTIC REGOLITH EJECTA AUDIT (610 Pa CO2, g = 3.721 m/s²)",
                    color=TEXT_COL, fontsize=13.5, fontweight="bold", y=0.95
                )
                gs2 = fig2.add_gridspec(1, 2, left=0.07, right=0.96, top=0.86, bottom=0.11, wspace=0.24)

                r_dist = np.hypot(pts[:, 0], pts[:, 1])
                z_h = pts[:, 2]
                is_gravel = pts[:, 4] > 0.5

                ax_l = fig2.add_subplot(gs2[0, 0])
                _style_ax(ax_l, f"Radial-Vertical Ballistic Envelope (Frame {best_f['local_frame']})", "Radial Distance r (m)", "Height z (m)")
                ax_l.scatter(r_dist[~is_gravel], z_h[~is_gravel], s=2.2, color=AMBER, alpha=0.45, label="Fine Hematite Dust")
                ax_l.scatter(r_dist[is_gravel], z_h[is_gravel], s=5.0, color=CYAN, alpha=0.75, label="Basalt Gravel Ejecta")
                ax_l.legend(facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8.5)

                ax_r = fig2.add_subplot(gs2[0, 1])
                _style_ax(ax_r, "Top-Down Jezero Pad Dispersion (XY Plane)", "X (m)", "Y (m)")
                ax_r.scatter(pts[~is_gravel, 0], pts[~is_gravel, 1], s=1.8, color=CRIMSON, alpha=0.35, label="Dust Plume")
                ax_r.scatter(pts[is_gravel, 0], pts[is_gravel, 1], s=4.0, color=EMERALD, alpha=0.7, label="Gravel Ring")
                ax_r.set_aspect("equal", adjustable="box")
                ax_r.legend(facecolor=DARK_BG, edgecolor=GRID_COL, labelcolor=TEXT_COL, fontsize=8.5)

                pdf.savefig(fig2, facecolor=DARK_BG)
                plt.close(fig2)

    print(f"[REPORT V6] Generated Dark Physics Telemetry Dossier PDF -> {out_pdf}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sim", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    generate_pdf_dossier(Path(args.sim), Path(args.out))

if __name__ == "__main__":
    main()
