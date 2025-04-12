import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from pydantic import EmailStr

from src.core.config import CONFIG
from src.core.logging import logger


def send_email(to_email: EmailStr, subject: str, message: str) -> None:
    """Function to send an email using smtplib"""
    try:
        msg = MIMEMultipart()
        msg["From"] = CONFIG.MAIL_FROM
        msg["To"] = to_email
        msg["Subject"] = subject

        msg.attach(MIMEText(message, "html"))

        with smtplib.SMTP(CONFIG.MAIL_SERVER, CONFIG.MAIL_PORT) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(CONFIG.MAIL_USERNAME, CONFIG.MAIL_PASSWORD)  # Log in to the server
            server.sendmail(CONFIG.MAIL_FROM, to_email, msg.as_string())  # Send the email
            logger.info(f"Email sent to {to_email} successfully")

    except smtplib.SMTPAuthenticationError:
        logger.error("Authentication failed. Check your username and app password.")
        raise

    except Exception:
        logger.exception(f"Failed to send email to {to_email}.")
        raise
