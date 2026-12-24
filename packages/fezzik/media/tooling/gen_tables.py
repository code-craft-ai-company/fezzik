#!/usr/bin/env python3
"""Writes the *_tables.lphc files from the arrays in the C sources of minimp3 (CC0), libopus and libvpx (BSD-3-Clause).

    gen_tables.py MINIMP3_DIR OPUS_DIR LIBVPX_DIR
"""
import re
import sys
import textwrap
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent


def numbers(path, name, defines=None):
    """All numbers of the C array `name`, in order, as text."""
    text = Path(path).read_text(errors="replace")
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    m = re.search(r"\b" + re.escape(name) + r"\s*(\[[^=;{]*\])\)?\s*(__attribute__\S*)?\s*=\s*\{", text)
    if not m:
        sys.exit(f"{name} is not in {path}")
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    body = text[m.end():i - 1]
    for k, v in (defines or {}).items():
        body = re.sub(r"\b" + k + r"\b", str(v), body)
    body = re.sub(r"\b[A-Z][A-Z0-9_]*\(([^()]*)\)", r"\1", body)
    out = []
    for item in re.split(r"[,{}]", body):
        item = item.strip()
        if item:
            item = re.sub(r"(?<=[0-9.])[fFuUlL]+\b", "", item)
            out.append(eval(item, {}, {}))
    return out


def func(name, doc, values):
    kind = "float" if any(isinstance(v, float) for v in values) else "int"
    items = ", ".join(repr(float(v)) if kind == "float" else str(v) for v in values)
    body = "\n".join(textwrap.wrap(items, 124, initial_indent="        ", subsequent_indent="        ", break_on_hyphens=False))
    return f"## {doc}\npub func {name}(): list[{kind}] {{\n    return [\n{body}];\n}}\n"


def write(name, head, funcs):
    (OUT / name).write_text("@mode(host.native)\n\n# " + head + " Made by tooling/gen_tables.py.\n\n" + "\n".join(funcs))
    print(name)


def mp3(d):
    h = Path(d) / "minimp3.h"
    write("mp3_tables.lphc", "Tables of MPEG audio layer III, from minimp3 (CC0).", [
        func("mp3Long", "Widths of the scale factor bands of long blocks: 8 sample rates of 23.", numbers(h, "g_scf_long")),
        func("mp3Short", "The same of short blocks, three windows each: 8 of 40.", pad(h, "g_scf_short", 40)),
        func("mp3Mixed", "The same of mixed blocks: 8 of 40.", pad(h, "g_scf_mixed", 40)),
        func("mp3Codes", "The Huffman trees: a negative entry leads on, others are 256 * bits + 16 * y + x.", numbers(h, "tabs")),
        func("mp3CodeStart", "Where the tree of each of the 32 tables starts.", numbers(h, "tabindex")),
        func("mp3Window", "The synthesis window: 15 rows of 16.", numbers(h, "g_win")),
    ])


def celt(d):
    c = Path(d) / "celt"
    m = c / "static_modes_float.h"
    write("celt_tables.lphc", "Tables of CELT, from libopus (BSD-3-Clause, LICENSE-opus.txt).", [
        func("celtBands", "Where the 21 bands start, in units of a short block's lines, and the end.", numbers(c / "modes.c", "eband5ms")),
        func("celtAllocation", "Bits by quality and band: 11 rows of 21, in 1/32 bit for each line.", numbers(c / "modes.c", "band_allocation")),
        func("celtLogN", "log2 of the bands' widths, in eighths.", numbers(m, "logN400")),
        func("celtCacheIndex", "Where in celtCacheBits a band's row starts: 5 sizes of 21.", numbers(m, "cache_index50")),
        func("celtCacheBits", "Rows: how many follow, then the bits - 1, in eighths, of each number of pulses.", numbers(m, "cache_bits50")),
        func("celtCaps", "The most bits that a band can use: 8 rows of 21.", numbers(m, "cache_caps50")),
        func("celtEnergyModel", "The first probability and the decay of the coarse energy: 4 sizes, inter and intra, 21 pairs.", numbers(c / "quant_bands.c", "e_prob_model")),
        func("celtMeans", "The mean energy of each band.", numbers_after(c / "quant_bands.c", "eMeans", "#else")[:21]),
    ])


def silk(d):
    s = Path(d) / "silk"
    pulses, pitch, ltp = s / "tables_pulses_per_block.c", s / "tables_pitch_lag.c", s / "tables_LTP.c"
    funcs = [
        func("silkGains", "The upper bits of a first gain: 3 signal types of 8.", numbers(s / "tables_gain.c", "silk_gain_iCDF")),
        func("silkGainSteps", "The steps from gain to gain.", numbers(s / "tables_gain.c", "silk_delta_gain_iCDF")),
        func("silkRates", "The rate level: 2 rows of 9.", numbers(pulses, "silk_rate_levels_iCDF")),
        func("silkPulses", "The number of pulses of a block: 10 rate levels of 18.", numbers(pulses, "silk_pulses_per_block_iCDF")),
        func("silkShells", "How pulses divide between two halves: 4 levels of 152.", sum((numbers(pulses, f"silk_shell_code_table{i}") for i in range(4)), [])),
        func("silkShellStart", "Where the row for a number of pulses starts.", numbers(pulses, "silk_shell_code_table_offsets")),
        func("silkSigns", "The signs: 6 kinds of 7.", numbers(pulses, "silk_sign_iCDF")),
        func("silkLags", "The upper part of a pitch lag.", numbers(pitch, "silk_pitch_lag_iCDF")),
        func("silkLagSteps", "The step from the last lag.", numbers(pitch, "silk_pitch_delta_iCDF")),
        func("silkContours", "The lag contour's number: for 8 kHz 11 and 3, else 34 and 12 of them.", sum((numbers(pitch, "silk_pitch_contour_" + n) for n in ("NB_iCDF", "10_ms_NB_iCDF", "iCDF", "10_ms_iCDF")), [])),
        func("silkContourLags", "The contours, one row for each subframe: 4 of 11, 2 of 3, 4 of 34, 2 of 12.", sum((numbers(s / "pitch_est_tables.c", "silk_CB_lags_" + n) for n in ("stage2", "stage2_10_ms", "stage3", "stage3_10_ms")), [])),
        func("silkPeriodicity", "Which of the three codebooks of filters.", numbers(ltp, "silk_LTP_per_index_iCDF")),
        func("silkFilterCodes", "The filters' numbers: 8, 16 and 32.", sum((numbers(ltp, f"silk_LTP_gain_iCDF_{i}") for i in range(3)), [])),
        func("silkFilters", "The filters of 5 taps.", sum((numbers(ltp, f"silk_LTP_gain_vq_{i}") for i in range(3)), [])),
        func("silkCosines", "2 cos over half a turn, in 1/4096.", numbers(s / "table_LSF_cos.c", "silk_LSFCosTab_FIX_Q12")),
        func("silkResampler", "The interpolation filters of the resampler: 12 of 4.", numbers(s / "resampler_rom.c", "silk_resampler_frac_FIR_12")),
    ]
    for kind, title in (("NB_MB", "Narrow"), ("WB", "Wide")):
        f = s / f"tables_NLSF_CB_{kind}.c"
        what = "up to 12 kHz, 10 frequencies" if kind != "WB" else "16 kHz, 16 frequencies"
        for c, name, doc in (
            (f"silk_NLSF_CB1_{kind}_Q8", "Shapes", "The 32 shapes of the spectrum"),
            ("silk_NLSF_CB1_Wght_Q9" if kind != "WB" else "silk_NLSF_CB1_WB_Wght_Q9", "Weights", "Their weights"),
            (f"silk_NLSF_CB1_iCDF_{kind}", "ShapeCodes", "Their numbers, unvoiced and voiced"),
            (f"silk_NLSF_CB2_SELECT_{kind}", "Select", "The code and the predictor of each pair of steps"),
            (f"silk_NLSF_CB2_iCDF_{kind}", "StepCodes", "The steps: 8 codes of 9"),
            (f"silk_NLSF_PRED_{kind}_Q8", "Predict", "The two predictors"),
            (f"silk_NLSF_DELTA_MIN_{kind}_Q15", "Apart", "How far the frequencies are apart at least"),
        ):
            funcs.append(func(f"silk{title}{name}", f"{doc} ({what}).", numbers(f, c)))
    write("silk_tables.lphc", "Tables of SILK, from libopus (BSD-3-Clause, LICENSE-opus.txt).", funcs)


def numbers_after(path, name, mark):
    text = Path(path).read_text()
    i = text.index(name)
    j = text.index(mark, i)
    tmp = Path("/tmp") / "gen_tables_part.c"
    tmp.write_text(text[j:])
    try:
        return numbers(tmp, name)
    finally:
        tmp.unlink()


def pad(h, name, n):
    out, row = [], []
    for v in numbers(h, name):
        row.append(v)
        if v == 0:
            out += row + [0] * (n - len(row))
            row = []
    return out


def vp9(d):
    c = Path(d) / "vp9" / "common"
    modes, coefs, scan, flt = c / "vp9_entropymode.c", c / "vp9_entropy.c", c / "vp9_scan.c", c / "vp9_filter.c"
    probs = sum((numbers(coefs, f"default_coef_probs_{n}x{n}") for n in (4, 8, 16, 32)), [])
    for name in ("default_skip_probs", "default_inter_mode_probs", "default_switchable_interp_prob", "default_intra_inter_p",
                 "default_comp_inter_p", "default_single_ref_p", "default_comp_ref_p", "default_if_y_probs", "default_if_uv_probs",
                 "default_partition_probs"):
        probs += numbers(modes, name)
    # The structures default_tx_probs (8x8, 16x16, 32x32) and default_nmv_context.
    probs += [100, 66, 20, 152, 15, 101, 3, 136, 37, 5, 52, 13]
    probs += [32, 64, 96]
    bits, rest = [136, 140, 148, 160, 176, 192, 224, 234, 234, 240], [128, 128, 64, 96, 112, 64, 64, 96, 64, 160, 128]
    probs += [128, 224, 144, 192, 168, 192, 176, 192, 198, 198, 245, 216] + bits + rest
    probs += [128, 216, 128, 176, 160, 176, 176, 192, 198, 198, 208, 208] + bits + rest
    for name in ("vp9_kf_y_mode_prob", "vp9_kf_uv_mode_prob", "vp9_kf_partition_probs"):
        probs += numbers(modes, name)
    assert len(probs) == 2933, len(probs)
    scans = sum((numbers(scan, f"{k}_scan_{n}x{n}") for n in (4, 8, 16) for k in ("default", "row", "col")), [])
    filters = ("sub_pel_filters_8", "sub_pel_filters_8lp", "sub_pel_filters_8s", "bilinear_filters")
    write("vp9_tables.lphc", "Tables of VP9, from libvpx (BSD-3-Clause, LICENSE-libvpx.txt).", [
        func("vp9Probs", "The first probabilities, in the order of the constants P_... of vp9.lphc.", probs),
        func("vp9Scans", "The orders of coefficients: default, by rows and by columns for 4x4, 8x8 and 16x16, then 32x32.",
             scans + numbers(scan, "default_scan_32x32")),
        func("vp9Pareto", "The probabilities of the tokens over 1 by the one that is sent: 255 rows of 8.", numbers(coefs, "vp9_pareto8_full")),
        func("vp9DcSteps", "The steps of the first coefficient.", numbers(c / "vp9_quant_common.c", "dc_qlookup")),
        func("vp9AcSteps", "The steps of the others.", numbers(c / "vp9_quant_common.c", "ac_qlookup")),
        func("vp9Filters", "Interpolation: regular, smooth, sharp and linear, 16 rows of 8 each.", sum((numbers(flt, n) for n in filters), [])),
        func("vp9Remap", "How far a probability moves.", numbers(Path(d) / "vp9" / "decoder" / "vp9_dsubexp.c", "inv_map_table")),
    ])


if __name__ == "__main__":
    mp3(sys.argv[1])
    celt(sys.argv[2])
    silk(sys.argv[2])
    vp9(sys.argv[3])
