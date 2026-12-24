"""Makes the End of Day PDF and emails it. Options: --sample (made-up data), --no-send."""
import json, os, smtplib, ssl, sys, datetime as dt
from email.message import EmailMessage
from pathlib import Path
import data, video

HISTORY = Path("fii_dii_history.json")


def make_pdf(sample):
    d = data.sample() if sample else data.collect()
    try:
        history = json.loads(HISTORY.read_text())
    except Exception:
        history = {}
    f = d.get("fiidii")
    if f and not sample:
        history[f["date"]] = {"FII": f["FII"]["net"], "DII": f["DII"]["net"]}
        history = dict(sorted(history.items(), key=lambda kv: dt.datetime.strptime(kv[0], "%d-%b-%Y"))[-30:])
        HISTORY.write_text(json.dumps(history))
    out = Path(f"EndOfDay_Market_{dt.datetime.now(data.IST):%Y-%m-%d}{'_SAMPLE' if sample else ''}.pdf")
    video.save_pdf(video.build(d, "end", {}, history), out, sample)
    return out, d


def send(pdf, d):
    sender = os.environ["GMAIL_ADDRESS"].strip()
    password = os.environ["GMAIL_APP_PASSWORD"].replace(" ", "")
    to = os.environ.get("REPORT_TO", "").strip() or sender
    latest = d["india"]["Nifty 50"]["date"]
    m = EmailMessage()
    m["Subject"] = f"End of Day Market Report, {dt.datetime.now(data.IST):%d %b %Y}" + (" (SAMPLE DATA)" if d["sample"] else "")
    m["From"], m["To"] = sender, to
    m.set_content(f"Your report is attached. Latest NSE session in the data: {latest}.\n\n"
                  "Automated report, for information only. Not investment advice.")
    m.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=120) as s:
        s.login(sender, password)
        s.send_message(m)


if __name__ == "__main__":
    pdf, d = make_pdf("--sample" in sys.argv)
    print("Created", pdf)
    if "--no-send" not in sys.argv:
        send(pdf, d)
        print("Email sent")
