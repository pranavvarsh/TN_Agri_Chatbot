"""Extract the TN and Central sections from TNAU's nested HTML tables."""

from pathlib import Path
from html import unescape
from urllib.request import urlopen
import re
import sys
from lxml import html

URL = "https://agritech.tnau.ac.in/expert_system/paddy/Schemes.html#cs"
DATA = Path(__file__).with_name("schemes.md")


def clean(s):
    s = " ".join(unescape(s).split())
    for a, b in [
        ("IAMWARM )", "IAMWARM)"),
        ("bythem", "by them"),
        ("Certifiedseeds", "Certified seeds"),
        ("otherFarm", "other Farm"),
        ("or50", "or 50"),
        ("&above", "& above"),
        ("agricultural1", "agricultural"),
        ("Agricult-ural", "Agricultural"),
    ]:
        s = s.replace(a, b)
    return re.sub(r",(?!\s)(?=[A-Za-z])", ", ", s)


def read(node):
    return clean(" ".join(node.itertext()))


def extract(raw):
    doc = html.fromstring(raw.decode("utf-8"))
    tables = doc.xpath("//table")
    if (
        len(tables) != 25
        or "Seed Multiplication" not in read(tables[4])
        or "2010-11" not in read(tables[24])
    ):
        raise ValueError(
            "Unrecognized TNAU layout. Check the table mapping before refreshing."
        )

    def rows(i):
        return [
            [read(c) for c in r.xpath("./td|./th")] for r in tables[i].xpath("./tr")
        ]

    def section(i, j):
        return tables[i].xpath("./tr")[j]

    def lines(node):
        for br in node.xpath(".//br"):
            br.tail = " § " + (br.tail or "")
        return [clean(x) for x in read(node).split("§") if clean(x)]

    out = [
        "# TNAU · Paddy schemes",
        "",
        f"[TNAU Agritech Portal]({URL})",
        "",
        "Historical reference. Rates, eligibility and contacts may have changed. Verify before applying.",
        "",
    ]
    scope = "Tamil Nadu"

    def add(name, **fields):
        out.extend([f"## {scope} | {name}", ""])
        for key, values in fields.items():
            if isinstance(values, str):
                values = [values]
            for v in dict.fromkeys(values):
                if v:
                    out.append(f"- **{key}** {v}")
        out.append("")

    a = rows(4)
    for title, start, end in [
        ("Paddy Seed Multiplication Scheme", 3, 7),
        ("Cereals Development Programme – Paddy (Macro Management Mode)", 9, 12),
        (a[12][0][3:], 13, 17),
        ("Seed Village Scheme", 18, 22),
    ]:
        benefits, rules, contacts = map(list, zip(*a[start:end]))
        if start == 18:
            benefits[-2:] = [
                " ".join(benefits[-2:])
                + " The portal does not label the two rates by category."
            ]
        add(title, Benefit=benefits, Eligibility=rules, Contact=contacts)
    b, e, c = [
        [read(k) for k in cell.xpath(".//li")] for cell in section(4, 23).xpath("./td")
    ]
    add(
        "National Food Security Mission Rice (NFSM)",
        Area=a[22][0].split(" in ")[-1].rstrip(":"),
        Benefit=b,
        Eligibility=e,
        Contact=c,
    )
    m, l, h, n, w, s, r, p, t, f = map(rows, range(5, 15))
    add(m[0][-1], Area=m[1][-1], Works=m[2][-1], Benefit=m[3][-1], Contact=m[4][-1])
    add(
        "Land Development Scheme",
        Area=l[1][-1],
        Works=l[2][-1],
        Benefit=l[3][-1],
        Eligibility=l[4][-1],
        Priority=l[5][-1],
        Contact=l[6][-1],
        Hire=[f"{item} — Rs. {rate} per hour with diesel" for _, item, rate in h[1:]],
    )
    add(
        n[0][-1],
        Area=n[1][-1],
        Works=[" – ".join(row[1:]) for row in w[1:]],
        Benefit=s[0][-1],
    )
    rain = lines(section(3, 20).xpath(".//p")[0])
    for i in (1, 3):
        add(
            rain[i],
            Area=rain[i + 1].split(":")[-1].strip(),
            Works=r[0][-1],
            Benefit=r[1][-1],
            Contact=r[2][-1],
        )
    rates = [f"{row[0]} · {t[0][j]} — {row[j]}" for row in t[1:3] for j in (1, 2)]
    add(
        p[0][-1],
        Area=p[1][-1],
        Works=p[2][-1],
        Benefit=rates + [" — ".join(t[3])],
        Eligibility=f[0][-1],
        Contact=f[1][-1],
    )
    title, x, y, z, group, info = lines(section(3, 28))
    add(title, Benefit=[x, y], Eligibility=z)
    offer, rule = info.split("3000 TANWABE")
    add(group, Benefit=offer.strip(), Eligibility="3000 TANWABE" + rule)
    scope = "Central"
    for name, rule, offer in rows(22)[1:] + rows(23)[1:]:
        add(name.replace("CropLoan", "Crop Loan"), Eligibility=rule, Benefit=offer)
    ic = lines(section(21, 4))
    add(
        "Integrated Cereal Development Programme (ICDP) – Rice",
        Funding=ic[1:3],
        Works=ic[4],
        Eligibility=ic[5:7],
        Benefit=ic[7],
        Contact=ic[8],
    )
    mini = lines(section(21, 6))
    add(
        "Minikit Programme for Rice",
        Funding=mini[1:4],
        Works=mini[4],
        Eligibility=mini[5],
        Contact=mini[6],
    )
    add(
        "Minimum Support Price (MSP) – Paddy 2010-11",
        Details=[read(x) for x in section(21, 7).xpath(".//li")],
        Price=[f"2010-11 paddy {row[1]} — {row[2]}" for row in rows(24)[1:]],
    )
    ins = section(21, 9)
    parts = [read(x) for x in ins.xpath(".//li")]
    add(
        "National Agricultural Insurance Scheme (NAIS)",
        Eligibility=lines(ins.xpath(".//p")[0])[2],
        Works=parts[:3],
        Agency=parts[3],
        Benefit=parts[4:],
    )
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        raw = Path(sys.argv[1]).read_bytes()
    else:
        with urlopen(URL.split("#")[0], timeout=30) as response:
            raw = response.read()
    md = extract(raw)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(md, encoding="utf8")
    tmp.replace(DATA)
    print(DATA, md.count("## "), "records")
