"""Fill the INFOTEH Word template (strict OOXML) with the paper text.

Usage: python build_docx.py <unpacked template dir>
Inline markup in text: *italic*, _{subscript}, ^{superscript}, [[fill-in]] (red, highlighted).
"""
import re
import sys
from xml.sax.saxutils import escape

D = sys.argv[1]
doc_path = f"{D}/word/document.xml"
x = open(doc_path, encoding="utf-8").read()

TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'


import os
REVIEW = os.environ.get("REVIEW") == "1"
WHO_COLOR = {"malcolm": "CC0000", "both": "00802A"}


def who(w):
    """Colour for a part in the review copy; None in the clean version."""
    return WHO_COLOR[w] if REVIEW else None


def run(text, italic=False, bold=False, va=None, fill=False, size=None, tnr=False, color=None):
    rpr = ""
    if tnr:
        rpr += TNR
    if bold:
        rpr += "<w:b/>"
    if italic:
        rpr += "<w:i/><w:iCs/>"
    if fill:
        rpr += '<w:color w:val="FF0000"/>'
    elif color:
        rpr += f'<w:color w:val="{color}"/>'
    if size:
        rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    if fill:
        rpr += '<w:highlight w:val="yellow"/>'
    if va:
        rpr += f'<w:vertAlign w:val="{va}"/>'
    rpr = f"<w:rPr>{rpr}</w:rPr>" if rpr else ""
    return f'<w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


TOK = re.compile(r"(\[\[.*?\]\]|\*[^*]+\*|_\{[^}]*\}|\^\{[^}]*\})")


def runs(s, **kw):
    out = []
    for part in TOK.split(s):
        if not part:
            continue
        if part.startswith("[["):
            out.append(run(part[2:-2].join("[]"), fill=True, **kw))
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(run(part[1:-1], italic=True, **kw))
        elif part.startswith("_{"):
            out.append(run(part[2:-1], va="subscript", **kw))
        elif part.startswith("^{"):
            out.append(run(part[2:-1], va="superscript", **kw))
        else:
            out.append(run(part, **kw))
    return "".join(out)


def para(style, s, jc=None, extra_runs="", color=None):
    ppr = f'<w:pStyle w:val="{style}"/>' + (f'<w:jc w:val="{jc}"/>' if jc else "")
    return f"<w:p><w:pPr>{ppr}</w:pPr>{extra_runs}{runs(s, color=color)}</w:p>"


def body(s, color=None):
    return para("BodyText", s, color=color)


def body_parts(parts):
    """A paragraph made of (text, colour) parts."""
    return ('<w:p><w:pPr><w:pStyle w:val="BodyText"/></w:pPr>'
            + "".join(runs(t, color=c) for t, c in parts) + "</w:p>")


def h1(s):
    return para("Heading1", s)


def h2(s):
    return para("Heading2", s)


def equation(expr, n):
    tab = "<w:r><w:tab/></w:r>"
    return (f'<w:p><w:pPr><w:pStyle w:val="equation"/></w:pPr>{tab}{runs(expr, tnr=True)}'
            f"{tab}{run(f'({n})', tnr=True)}</w:p>")


TBLPR = ('<w:tblPr><w:tblW w:w="0pt" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>'
         '<w:top w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '<w:start w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '<w:bottom w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '<w:end w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '<w:insideH w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '<w:insideV w:val="single" w:sz="2" w:space="0" w:color="auto"/>'
         '</w:tblBorders><w:tblLayout w:type="fixed"/>'
         '<w:tblLook w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/>'
         '</w:tblPr>')


def table(caption, header, rows, widths_pt, first_col_left=True):
    def cell(text, w, head, left, keep):
        style = "tablecolhead" if head else "tablecopy"
        jc = "" if head else f'<w:jc w:val="{"start" if left else "center"}"/>'
        kn = "<w:keepNext/>" if keep else ""  # keep the table in one piece
        return (f'<w:tc><w:tcPr><w:tcW w:w="{w}pt" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
                f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{kn}{jc}</w:pPr>{runs(text)}</w:p></w:tc>')

    def row(cells, head, keep=True):
        trpr = '<w:trPr><w:cantSplit/>' + ('<w:tblHeader/>' if head else '') + '<w:jc w:val="center"/></w:trPr>'
        return "<w:tr>" + trpr + "".join(
            cell(c, w, head, first_col_left and i == 0, keep) for i, (c, w) in enumerate(zip(cells, widths_pt))) + "</w:tr>"

    grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{int(w * 20)}"/>' for w in widths_pt) + "</w:tblGrid>"
    tbl = "<w:tbl>" + TBLPR + grid + row(header, True) + "".join(row(r, False, k < len(rows) - 1) for k, r in enumerate(rows)) + "</w:tbl>"
    spacer = '<w:p><w:pPr><w:pStyle w:val="BodyText"/><w:spacing w:after="0pt"/></w:pPr></w:p>'
    head = para("tablehead", caption).replace('<w:pPr><w:pStyle w:val="tablehead"/>', '<w:pPr><w:pStyle w:val="tablehead"/><w:keepNext/>')
    return head + tbl + spacer


IMAGES = []  # (rId, src path, media name)
FIGDIR = sys.argv[2] if len(sys.argv) > 2 else None


def picture(src, width_pt=243):
    import os
    from PIL import Image
    n = len(IMAGES) + 1
    rid, name = f"rIdFig{n}", f"figure{n}.png"
    IMAGES.append((rid, src, name))
    w, h = Image.open(src).size
    cx = int(width_pt * 12700); cy = int(cx * h / w)
    A = 'xmlns:a="http://purl.oclc.org/ooxml/drawingml/main"'
    PIC = 'xmlns:pic="http://purl.oclc.org/ooxml/drawingml/picture"'
    return (f'<w:p><w:pPr><w:keepNext/><w:jc w:val="center"/><w:spacing w:before="6pt" w:after="0pt"/></w:pPr>'
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{100 + n}" name="Figure {n}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks {A} noChangeAspect="1"/>'
            f'</wp:cNvGraphicFramePr><a:graphic {A}><a:graphicData uri="http://purl.oclc.org/ooxml/drawingml/picture">'
            f'<pic:pic {PIC}><pic:nvPicPr><pic:cNvPr id="{100 + n}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            f'</wp:inline></w:drawing></w:r></w:p>')


def figure(path, caption):
    import os
    if FIGDIR:
        base = os.path.basename(path)
        for cand in [base.replace(".png", "_col.png"), base]:
            src = os.path.join(FIGDIR, cand)
            if os.path.exists(src):
                return picture(src) + para("figurecaption", caption)
    ph = (f'<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:before="60pt" w:after="60pt"/></w:pPr>'
          f'{run(f"[Insert figure: {path}]", fill=True, size=16)}</w:p>')
    return ph + para("figurecaption", caption)


# ------------------------------------------------------------------ content
TITLE = ("Regional Greenhouse Gas Emissions from Load-Dependent Conversion Losses "
         "in Uninterruptible Power Supplies")

AUTHORS = [("Admir Demir", "*Voltium.ai*", "Sarajevo, Bosnia and Herzegovina", "admir.demir@voltium.ai"),
           ("Malcolm Duerod", "*International Burch University*", "Sarajevo, Bosnia and Herzegovina",
            "malcolm.duerod@ibu.edu.ba")]

ABSTRACT = (
    "The greenhouse gas emissions caused by uninterruptible power supply conversion losses depend not only on "
    "how efficiently a unit operates but also on where it operates. This paper quantifies both effects by "
    "combining load-point efficiency data for 911 ENERGY STAR certified uninterruptible power supply records "
    "with subregional emission rates from the U.S. Environmental Protection Agency eGRID2023 database. For a "
    "constant 100 kW critical load served by double-conversion units rated 10 kW or more (150 products), "
    "operating at 25 instead of 75 percent loading increased the median annual conversion loss from 38.4 MWh "
    "to 48.1 MWh, an increase of 25 percent. The emissions attributable to the same losses differed by a "
    "factor of 2.9 across the selected eGRID subregions, from 9.4 to 27.2 tonnes of carbon dioxide equivalent "
    "per year at 25 percent loading, so the location of an installation changed its emissions more than its "
    "loading did. Non-baseload emission rates, which approximate avoided rather than attributed emissions, "
    "gave higher estimates, and high-efficiency operating modes reduced losses by about two thirds or more. "
    "Efficiency measures for critical power systems should therefore be prioritized and reported using "
    "region-specific emission rates.")

KEYWORDS = ("uninterruptible power supply, energy efficiency, conversion losses, greenhouse gas emissions, "
            "eGRID, ENERGY STAR")

P = []
P.append(h1("Introduction"))
P.append(body(
    "Uninterruptible power supply (UPS) systems are used in data centers, telecommunications, healthcare, "
    "industrial processes and financial systems, where an interruption of supply can have unacceptable "
    "consequences. A UPS conditions the incoming supply and bridges interruptions until normal supply returns "
    "or an alternative source starts."))
P.append(body(
    "This protection is not free. Rectifiers, inverters, filters, battery chargers, control circuits and fans "
    "dissipate part of the input power as heat. Because a UPS protecting a continuous load operates for 8760 "
    "hours per year, an efficiency difference of one percentage point can amount to several megawatt-hours of "
    "electricity annually. UPS efficiency also depends on loading: units selected with large reserve capacity "
    "for redundancy, growth or inrush currents often operate at 25–50% of their rating rather than near their "
    "most efficient point."))
P.append(body_parts([
    ("The environmental consequence of these losses depends on location. The same electricity consumption causes "
     "different greenhouse gas emissions in grid regions with different generation mixes [1], [2]. Reporting "
     "energy losses alone therefore does not describe the operational climate impact of a UPS installation. ", None),
    ("Previous work has examined UPS selection and energy-efficiency criteria [3], the technical and policy "
     "potential for reducing UPS energy use [4], and spatially resolved emission factors for electricity "
     "consumption [2]. These strands are usually treated separately.", who("malcolm")),
    (" This paper combines certified partial-load efficiency data with regional emission factors to compare the "
     "influence of UPS loading, operating mode, product choice, and location on emissions attributable to "
     "conversion losses.", None)]))
P.append(body(
    "The contributions are: (i) a regional assessment of the emissions attributable to UPS losses across eGRID "
    "subregions chosen by a predefined rule; (ii) a comparison of this regional effect with the effects of "
    "loading and operating mode, based on certified data for 150 double-conversion products; (iii) a comparison "
    "of attributed (total-output) and avoided (non-baseload) emission estimates; and (iv) a reproducible "
    "preparation of the public ENERGY STAR UPS data, with sensitivity analyses over product class, rating and "
    "tested configuration. The analysis covers operational "
    "electricity losses only; manufacturing, batteries, cooling energy and end-of-life are outside its scope."))

P.append(h1("Data Sources"))
P.append(body(
    "Only publicly available datasets published by a U.S. government agency were used: the ENERGY STAR "
    "certification data and the eGRID emission database, both maintained by the U.S. Environmental Protection "
    "Agency (EPA). Using certified, publicly reported data instead of individual manufacturers’ data sheets keeps "
    "the analysis independent of vendor claims and allows it to be reproduced by others."))
P.append(h2("ENERGY STAR UPS Data"))
P.append(body(
    "The ENERGY STAR Certified Uninterruptible Power Supplies dataset (dataset identifier ifxy-2uty) was "
    "downloaded on 3 December 2026 and contained 911 records [5]. For each product it reports the efficiency "
    "measured at 25, 50, 75 and 100% of rated output under the ENERGY STAR test method [6], separately for the "
    "minimum and maximum tested configuration and for the lowest and highest input-dependency normal mode. "
    "Input dependency follows the IEC 62040-3 classification into voltage and frequency independent (VFI), "
    "voltage independent (VI) and voltage and frequency dependent (VFD) operation [7]. The dataset also reports "
    "the rated active output power, topology and energy-storage technology."))
P.append(body(
    "The principal analysis uses the minimum tested configuration and the lowest input-dependency mode, "
    "restricted to products that offer a VFI (double-conversion) mode and have a rated output of at least "
    "10 kW. For these products the lowest-dependency mode is the double-conversion mode that a critical load "
    "of the size studied would normally use."))
P.append(h2("eGRID Emission Rates"))
P.append(body(
    "Regional emission rates were taken from eGRID2023, revision 2 (June 2025) [8]. The analysis uses the "
    "subregion annual CO_{2}-equivalent (CO_{2}e) total-output emission rate, which EPA recommends for "
    "location-based estimates of emissions from electricity use [9], and the CO_{2}e non-baseload rate for a "
    "sensitivity analysis of avoided emissions. Both are given in lb/MWh. The U.S. average was taken from the "
    "national-level table."))
P.append(body(
    "Regions were selected by a rule fixed before any emissions were calculated: CAMX (California) and the "
    "U.S. average, plus the subregions closest to the midpoints of the lowest, middle and highest quartiles of "
    "the subregion total-output rates (12.5th, 50th and 87.5th percentiles). This selected NEWE (target "
    "556 lb/MWh), SPNO (868 lb/MWh) and SRMW (1234 lb/MWh)."))

P.append(h1("Methodology"))
P.append(h2("Data Preparation"))
P.append(body(
    "The records were reduced to one per manufacturer and model number, efficiency values outside "
    "0 < η ≤ 1 were set to missing (one value), and records without any efficiency value were removed. "
    "Product families listed under several model numbers with the same manufacturer, rating and identical "
    "efficiency curve were collapsed to one record. No missing value was imputed. Table I shows the resulting "
    "sample; the 150 products complete at all four load points form the principal sample. They come from 18 "
    "manufacturers and are rated 10–1000 kW (median 30 kW)."))
P.append(table("Dataset Preparation (Principal Sample)",
               ["Processing step", "Records"],
               [["Original download", "911"],
                ["One record per manufacturer and model", "898"],
                ["With at least one valid efficiency value", "898"],
                ["Identical product families collapsed", "684"],
                ["Offers a VFI (double-conversion) mode", "380"],
                ["Rated output of at least 10 kW", "153"],
                ["Complete at all four load points", "150"]],
               [170, 55]))
P.append(h2("Conversion Loss"))
P.append(body("UPS efficiency is the ratio of useful output power *P*_{out} to input power *P*_{in}:"))
P.append(equation("η = *P*_{out} / *P*_{in}.", 1))
P.append(body("The conversion loss is therefore"))
P.append(equation("*P*_{loss} = *P*_{in} − *P*_{out} = *P*_{out} (1/η − 1).", 2))
P.append(body("With *P*_{loss} in kW and *H* annual operating hours, the annual loss in MWh is"))
P.append(equation("*E*_{loss} = *P*_{loss} *H* / 1000.", 3))
P.append(h2("Constant-Output Sizing Scenarios"))
P.append(body(
    "A continuous critical load of *P*_{out} = 100 kW with *H* = 8760 h was assumed. The useful output was kept "
    "constant while the loading varied, implying rated capacities of 400, 200, 133.3 and 100 kW at 25, 50, 75 "
    "and 100% loading. The 100% case is an analytical reference, not a recommended design, because it leaves "
    "no reserve. The median efficiency at each load point was used as the central estimate, and the 25th and "
    "75th percentiles described the variability among products."))
P.append(h2("Regional Emissions"))
P.append(body("Location-based emissions in tonnes of CO_{2}e were calculated as"))
P.append(equation("*M* = *E*_{loss} *EF* · 0.453592 / 1000,", 4))
P.append(body(
    "where *EF* is the eGRID rate in lb/MWh and 0.453592 converts pounds to kilograms. The factor is applied "
    "only to the conversion loss, not to the energy delivered to the protected load, which would be consumed "
    "with or without the UPS."))
P.append(h2("Statistical Analysis"))
P.append(body(
    "Differences between load points were tested on the complete-case sample with the Friedman test [10], with "
    "Kendall’s *W* as effect size [11]. Pairwise comparisons used the Wilcoxon signed-rank test [12] with Holm "
    "correction [13], reporting the median paired difference and the matched-pairs rank-biserial correlation "
    "*r*. Data extraction, cleaning, transformation and analysis were carried out by the authors in Python, and "
    "all results were checked against the exported result tables. The code is available online [14]."))
P.append(h2("Sensitivity Analyses"))
P.append(body(
    "The analysis was repeated for (i) all products regardless of mode and rating, (ii) VFI-capable products of "
    "all ratings, (iii) the highest input-dependency mode (typically an eco or bypass mode) of VFI-capable "
    "products of at least 10 kW, and (iv) the maximum tested configuration. Non-baseload emission rates were "
    "applied as an alternative to total-output rates. Changes in critical load or operating hours scale all "
    "losses linearly through (2) and (3) and are therefore not reported separately."))

P.append(h1("Results"))
P.append(h2("Efficiency by Load Point"))
P.append(body(
    "Table II and Fig. 1 summarize the efficiency distribution of the principal sample. The median efficiency "
    "increased from 94.8% at 25% load to 95.7% at 50% and 95.8% at 75%, and decreased slightly to 95.6% at "
    "full load. The load points differed significantly (Friedman χ^{2}(3) = 171.99, *p* < 0.001, *W* = 0.38). "
    "The largest paired differences were between 25% and 50% load (median +0.80 percentage points, *r* = 0.94) "
    "and between 25% and 75% load (+0.60 points, *r* = 0.73); all Holm-corrected pairwise differences were "
    "significant (*p* ≤ 0.002). The median paired difference between 50% and 75% load was −0.15 points although "
    "the marginal medians differ by +0.1 points; the two statistics describe different quantities and are both "
    "reported."))
P.append(table("Efficiency by Load Point (Principal Sample, n = 150)",
               ["Load (%)", "Mean (%)", "Median (%)", "25th pct. (%)", "75th pct. (%)"],
               [["25", "94.76", "94.80", "93.83", "95.80"],
                ["50", "95.65", "95.70", "94.80", "96.48"],
                ["75", "95.54", "95.80", "94.50", "96.60"],
                ["100", "95.16", "95.60", "93.80", "96.48"]],
               [40, 45, 45, 50, 50], first_col_left=False))
P.append(figure("results_vfi_10kw/fig1_efficiency_boxplot.png",
                "Efficiency of the 150 products in the principal sample at each load point."))
P.append(h2("Annual Conversion Losses"))
P.append(body(
    "Table III and Fig. 2 give the annual losses for the 100 kW load. Operating at 25% loading caused "
    "48.1 MWh/yr of conversion loss, compared with 38.4 MWh/yr at 75% loading, an increase of 9.7 MWh/yr or "
    "25%. Losses at 50% and 75% loading were almost equal. Variation among products was larger than the "
    "loading effect: the interquartile range at any loading spanned 15–26 MWh/yr."))
P.append(table("Annual Conversion Losses for a 100 kW Continuous Load",
               ["Load (%)", "Rating (kW)", "Median η (%)", "Loss (kW)", "Annual loss, MWh (IQR)"],
               [["25", "400", "94.80", "5.49", "48.05 (38.41–57.65)"],
                ["50", "200", "95.70", "4.49", "39.36 (32.01–48.05)"],
                ["75", "133.3", "95.80", "4.38", "38.41 (30.83–50.98)"],
                ["100", "100", "95.60", "4.60", "40.32 (32.01–57.90)"]],
               [38, 38, 42, 34, 88], first_col_left=False))
P.append(figure("results_vfi_10kw/fig2_annual_loss.png",
                "Annual conversion loss for a 100 kW continuous load by UPS loading. Bars show the median "
                "product, whiskers the interquartile range of products."))
P.append(h2("Regional Emissions"))
P.append(body(
    "Table IV and Fig. 3 show the emissions attributable to these losses. For the median product at 25% "
    "loading, emissions ranged from 9.4 t CO_{2}e/yr in CAMX to 27.2 t/yr in SRMW. Because the emission rates "
    "of the selected subregions differ by a factor of 2.9, the same loss and the same efficiency improvement "
    "translate into emissions that differ by the same factor. The 9.65 MWh/yr penalty of 25% loading "
    "corresponds to 1.88 t/yr in CAMX and 5.47 t/yr in SRMW."))
P.append(table("Annual CO_{2}e Emissions from Conversion Losses (t/yr, Median Product)",
               ["Region", "Rate (lb/MWh)", "25%", "50%", "75%", "100%"],
               [["CAMX", "429.98", "9.37", "7.68", "7.49", "7.86"],
                ["NEWE", "543.18", "11.84", "9.70", "9.46", "9.93"],
                ["SPNO", "867.74", "18.91", "15.49", "15.12", "15.87"],
                ["SRMW", "1248.58", "27.21", "22.29", "21.75", "22.83"],
                ["U.S.", "770.88", "16.80", "13.76", "13.43", "14.10"]],
               [38, 48, 37, 37, 37, 37]))
P.append(figure("results_vfi_10kw/fig3_regional_co2e.png",
                "Annual CO_{2}e emissions attributable to UPS conversion losses by eGRID subregion and UPS "
                "loading (100 kW load, median product)."))
P.append(h2("Attributed Versus Avoided Emissions"))
P.append(body(
    "Total-output rates attribute to the UPS its share of average grid emissions, whereas non-baseload rates "
    "approximate the emissions avoided when consumption is reduced. Across loadings, product interquartile "
    "ranges and selected regions, the principal sample gave 6.01–32.79 t/yr with total-output rates and "
    "12.44–50.02 t/yr with non-baseload rates. Estimates based on non-baseload rates are therefore higher for "
    "the selected cases, but they answer a different question and should not replace total-output rates in a "
    "location-based inventory."))
P.append(h2("Operating Mode and Sample"))
P.append(body(
    "Table V compares the samples. The loading penalty stayed between 7.1 and 11.1 MWh/yr in every sample, "
    "well below the regional factor of 2.9. Smaller VFI units were markedly less efficient, raising absolute "
    "losses, whereas the highest input-dependency mode reduced losses by about 63% at 25% loading and 75% at "
    "75% loading relative to the principal sample. That comparison is between product classes rather than "
    "identical units, and such modes trade part of the isolation from the grid for efficiency."))
P.append(table("Sensitivity of Annual Losses to the Sample (100 kW, Median Product)",
               ["Sample", "n", "25% (MWh)", "75% (MWh)", "Penalty (MWh)"],
               [["VFI, ≥10 kW (principal)", "150", "48.1", "38.4", "9.7"],
                ["VFI, all ratings", "358", "68.0", "56.9", "11.1"],
                ["All products", "637", "39.4", "30.8", "8.5"],
                ["VFI, ≥10 kW, highest mode", "81", "17.9", "9.7", "8.1"],
                ["VFI, ≥10 kW, max. config.", "44", "38.9", "31.8", "7.1"]],
               [86, 24, 42, 42, 44]))

P.append(h1("Discussion"))
P.append(body(
    "The location of a UPS installation changed its emissions more than its loading did. In the principal "
    "sample, light loading increased losses by about a quarter, while the region changed the resulting "
    "emissions by a factor of almost three; product selection mattered as much as loading, since the "
    "interquartile range of products exceeded the loading penalty. For an operator with several sites, "
    "right-sizing or efficiency upgrades therefore reduce emissions most in high-emission subregions such as "
    "SRMW, and an inventory that applies one average factor to all sites misstates where the emissions occur.", color=who("both")))
P.append(body(
    "These results support checking efficiency across the expected operating range during UPS selection, "
    "using modular architectures where they keep modules near their efficient load, and monitoring actual "
    "loading after installation. They do not argue for removing reserve capacity, which is driven by "
    "redundancy, maintenance and safety requirements. Total-output rates estimate the average emissions "
    "attributable to electricity use, whereas non-baseload rates indicate emissions that may be avoided by "
    "reducing it; the two answer different questions and are reported separately.", color=who("both")))
P.append(body(
    "The study has limitations. Certified efficiencies come from standardized tests and may differ from field "
    "operation under varying temperature, power factor, battery state and ageing. Annual average emission "
    "rates do not capture hourly variation. Constant loads simplify real demand profiles, and the cooling "
    "energy needed to remove the dissipated heat is excluded, so the facility-level effect is likely larger. "
    "Finally, the analysis covers operational emissions only and is not a life-cycle assessment.", color=who("both")))

P.append(h1("Conclusion"))
P.append(body(
    "This paper quantified how the location of a UPS installation and its loading affect the emissions caused "
    "by conversion losses, using public ENERGY STAR efficiency data and eGRID emission rates. For a 100 kW load "
    "served by double-conversion units of at least 10 kW, operation at 25 instead of 75% loading increased "
    "annual losses from 38.4 to 48.1 MWh, whereas the emissions from the same losses differed by a factor of "
    "2.9 between the selected U.S. subregions, and non-baseload rates gave higher estimates of avoidable "
    "emissions. Efficiency measures for UPS systems should therefore be prioritized and reported with "
    "region-specific emission rates, alongside reliability, redundancy and safety requirements. Future work "
    "should use measured load profiles, include cooling energy and apply hourly emission factors.", color=who("both")))

P.append(para("Heading5", "Acknowledgment"))
P.append(body(
    "This research received no external funding. Voltium.ai, the first author’s affiliation, did not fund or "
    "influence the study design, analysis or conclusions.", color=who("both")))
P.append(body(
    "The authors designed the study and carried out the data extraction, cleaning and analysis. Claude "
    "(Anthropic) was used to assist with language editing and with writing parts of the analysis code. The "
    "authors reviewed and verified all code, calculations, results, references and manuscript text, and take "
    "full responsibility for the content.", color=who("both")))

P.append(para("Heading5", "References"))
REFS = [
    "M. Sotos, “GHG Protocol Scope 2 guidance,” World Resources Institute, Washington, DC, USA, 2015.",
    "T. Ghosh, W. W. Ingwersen, M. Jamieson, T. R. Hawkins, S. Cashman, T. Hottle, A. Carpenter, and K. Richa, "
    "“Derivation and assessment of regional electricity generation emission factors in the USA,” *Int. J. Life "
    "Cycle Assess.*, vol. 28, pp. 156–171, 2023, doi: 10.1007/s11367-022-02113-1.",
    "A. Moreno-Muñoz, J. J. G. de la Rosa, J. M. Flores-Arias, F. J. Bellido-Outerino, and A. Gil-de-Castro, "
    "“Energy efficiency criteria in uninterruptible power supply selection,” *Applied Energy*, vol. 88, no. 4, "
    "pp. 1312–1321, 2011, doi: 10.1016/j.apenergy.2010.08.017.",
    "P. Moura, C. Nuttall, B. Harrison, C. Jehle, and A. T. de Almeida, “Energy savings potential of "
    "uninterruptible power supplies in European Union,” *Energy Efficiency*, vol. 9, pp. 993–1013, 2016, "
    "doi: 10.1007/s12053-015-9406-7.",
    "U.S. Environmental Protection Agency, “ENERGY STAR certified uninterruptible power supplies,” dataset "
    "ifxy-2uty. Accessed: Dec. 3, 2026. [Online]. Available: https://data.energystar.gov/resource/ifxy-2uty",
    "U.S. Environmental Protection Agency, “ENERGY STAR program requirements product specification for "
    "uninterruptible power supplies, version 2.0,” May 2017.",
    "*Uninterruptible Power Systems (UPS) – Part 3: Method of Specifying the Performance and Test "
    "Requirements*, IEC 62040-3:2011, 2nd ed., 2011.",
    "U.S. Environmental Protection Agency, “Emissions & Generation Resource Integrated Database (eGRID2023), "
    "revision 2,” Jun. 2025. [Online]. Available: https://www.epa.gov/egrid",
    "U.S. Environmental Protection Agency, “eGRID2023 technical guide,” Jan. 2025. [Online]. Available: "
    "https://www.epa.gov/egrid",
    "M. Friedman, “The use of ranks to avoid the assumption of normality implicit in the analysis of "
    "variance,” *J. Amer. Statist. Assoc.*, vol. 32, no. 200, pp. 675–701, 1937.",
    "M. G. Kendall and B. Babington Smith, “The problem of *m* rankings,” *Ann. Math. Statist.*, vol. 10, "
    "no. 3, pp. 275–287, 1939.",
    "F. Wilcoxon, “Individual comparisons by ranking methods,” *Biometrics Bull.*, vol. 1, no. 6, pp. 80–83, "
    "1945.",
    "S. Holm, “A simple sequentially rejective multiple test procedure,” *Scand. J. Statist.*, vol. 6, no. 2, "
    "pp. 65–70, 1979.",
    "A. Demir and M. Duerod, “ups-loss-emissions: Analysis code for UPS conversion losses and regional "
    "emissions,” GitHub repository, 2026. [Online]. Available: https://github.com/DemirAdmir/ups-loss-emissions",
]
for r in REFS:
    P.append(f'<w:p><w:pPr><w:pStyle w:val="references"/><w:ind w:start="17.70pt" w:hanging="17.70pt"/>'
             f"</w:pPr>{runs(r, color=who('malcolm'))}</w:p>")

# ------------------------------------------------------------------ splice
def para_start(pos):
    return max(x.rfind("<w:p ", 0, pos), x.rfind("<w:p>", 0, pos))


# Title
i = x.index("Paper Title")
s, e = para_start(i), x.index("</w:p>", i) + 6
banner = ''
if REVIEW:
    banner = ('<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:after="6pt"/></w:pPr>'
              + run('REVIEW COPY – ', bold=True, size=18)
              + run('red: Malcolm', size=18, color=WHO_COLOR['malcolm']) + run('   •   ', size=18)
              + run('green: Admir and Malcolm together', size=18, color=WHO_COLOR['both'])
              + run('   •   black: Admir', size=18) + '</w:p>')
x = x[:s] + banner + f'<w:p><w:pPr><w:pStyle w:val="papertitle"/></w:pPr>{runs(TITLE, color=who("both"))}</w:p>' + x[e:]

# Remove sub-title note
i = x.index("Sub-titles are not captured")
s, e = para_start(i), x.index("</w:p>", i) + 6
x = x[:s] + x[e:]

# Authors: replace from first author paragraph to the 3-column section break
i = x.index("<w:t>line 1</w:t>")
s = para_start(i)
cols = x.index('<w:cols w:num="3"', s)
e = para_start(cols)
auth = []
for k, (name, *lines) in enumerate(AUTHORS):
    sz = 18
    br = "<w:r><w:br/></w:r>"
    colbr = ""  # the continuous two-column section balances one author per column
    auth.append(
        f'<w:p><w:pPr><w:pStyle w:val="Author"/><w:spacing w:before="5pt" w:beforeAutospacing="1"/></w:pPr>'
        f"{runs(name, size=sz)}" + "".join(f"{br}{runs(l, size=sz)}" for l in lines) + "</w:p>")
x = x[:s] + "".join(auth) + x[e:]
x = x.replace('<w:cols w:num="3" w:space="36pt"/>', '<w:cols w:num="2" w:space="36pt"/>')
# drop the stray column break that sat in the second (empty) author section
x = re.sub(r'(<w:cols w:num="2" w:space="36pt"/><w:docGrid w:linePitch="360"/></w:sectPr></w:pPr>)'
           r'<w:r><w:br w:type="column"/></w:r>', r"\1", x)

# Body: from Abstract paragraph to the final two-column section paragraph
i = x.index("<w:t>Abstract</w:t>")
s = para_start(i)
j = x.index("IEEE conference templates contain guidance text")
f = para_start(j)
abstract = (f'<w:p><w:pPr><w:pStyle w:val="Abstract"/></w:pPr>{run("Abstract", italic=True)}{run("—")}'
            f"{runs(ABSTRACT, color=who('both'))}</w:p>")
keywords = f'<w:p><w:pPr><w:pStyle w:val="Keywords"/></w:pPr>{run("Keywords—", color=who("both"))}{runs(KEYWORDS, color=who("both"))}</w:p>'
x = x[:s] + abstract + keywords + "".join(P) + x[f:]

# Final paragraph: keep its section properties, drop the red guidance text and the text box
f = para_start(x.index("IEEE conference templates contain guidance text"))
ppr_end = x.index("</w:pPr>", f) + len("</w:pPr>")
last_sect = x.rindex("<w:sectPr")
x = x[:ppr_end] + "</w:p>" + x[last_sect:]
# that paragraph's pPr asks for red bold text: harmless (empty), but clear it
open(doc_path, "w", encoding="utf-8").write(x)

if IMAGES:
    import os, shutil
    os.makedirs(f"{D}/word/media", exist_ok=True)
    rels_p = f"{D}/word/_rels/document.xml.rels"
    rels = open(rels_p, encoding="utf-8").read()
    add = ""
    for rid, src, name in IMAGES:
        shutil.copy(src, f"{D}/word/media/{name}")
        add += (f'<Relationship Id="{rid}" Type="http://purl.oclc.org/ooxml/officeDocument/relationships/image" '
                f'Target="media/{name}"/>')
    open(rels_p, "w", encoding="utf-8").write(rels.replace("</Relationships>", add + "</Relationships>"))
    ct_p = f"{D}/[Content_Types].xml"
    ct = open(ct_p, encoding="utf-8").read()
    if 'Extension="png"' not in ct:
        ct = ct.replace('<Default Extension="xml"', '<Default Extension="png" ContentType="image/png"/><Default Extension="xml"')
        open(ct_p, "w", encoding="utf-8").write(ct)
print("ok", len(P), "body blocks")
