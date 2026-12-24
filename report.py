"""Makes the End of Day PDF and emails it. Options: --sample (made-up data), --no-send."""
import json, os, smtplib, ssl, sys, time, datetime as dt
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


def login_details():
    sender = os.environ.get("GMAIL_ADDRESS", "").strip()
    password = "".join(os.environ.get("GMAIL_APP_PASSWORD", "").split())
    # these messages never show the values themselves
    if "@" not in sender:
        sys.exit("SECRET PROBLEM: GMAIL_ADDRESS is missing or is not a full email address.")
    if len(password) != 16 or not (password.isascii() and password.isalpha()):
        sys.exit(f"SECRET PROBLEM: GMAIL_APP_PASSWORD should be 16 letters, but has {len(password)} characters "
                 "or contains non-letters. Use a Google app password, not your normal password.")
    return sender, password


def deliver(message, sender, password):
    ctx = ssl.create_default_context()
    for attempt, port in enumerate((465, 587, 465, 587), 1):
        try:
            if port == 465:
                server = smtplib.SMTP_SSL("smtp.gmail.com", port, context=ctx, timeout=120)
            else:
                server = smtplib.SMTP("smtp.gmail.com", port, timeout=120)
            with server as s:
                if port == 587:
                    s.starttls(context=ctx)
                s.login(sender, password)
                s.send_message(message)
            return
        except smtplib.SMTPAuthenticationError as e:
            sys.exit(f"GMAIL REFUSED THE SIGN-IN (code {e.smtp_code}). Create a new app password for the same "
                     "account as GMAIL_ADDRESS and update the secret.")
        except (smtplib.SMTPServerDisconnected, ConnectionError, TimeoutError) as e:
            print(f"Attempt {attempt} on port {port} failed: {type(e).__name__}")
            time.sleep(15 * attempt)
    sys.exit("GMAIL CLOSED THE CONNECTION every time. Check both secrets, then create a new app password.")


def send(pdf, d):
    sender, password = login_details()
    to = os.environ.get("REPORT_TO", "").strip() or sender
    latest = d["india"]["Nifty 50"]["date"]
    m = EmailMessage()
    m["Subject"] = f"End of Day Market Report, {dt.datetime.now(data.IST):%d %b %Y}" + (" (SAMPLE DATA)" if d["sample"] else "")
    m["From"], m["To"] = sender, to
    m.set_content(f"Your report is attached. Latest NSE session in the data: {latest}.\n\n"
                  "Automated report, for information only. Not investment advice.")
    m.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)
    deliver(m, sender, password)


if __name__ == "__main__":
    pdf, d = make_pdf("--sample" in sys.argv)
    print("Created", pdf)
    if "--no-send" not in sys.argv:
        send(pdf, d)
        print("Email sent")
