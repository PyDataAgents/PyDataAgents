import os

from dotenv import load_dotenv
import pytest
import resend

from pydag.nodes.utils.ResendAction import ResendAction

def test_resend_simple_mail():
    load_dotenv()
    
    if not os.getenv("RESEND_API_KEY"):
        pytest.skip("No [RESEND_API_KEY] in .env")
        
    resend.api_key = os.getenv("RESEND_API_KEY")

    r = resend.Emails.send({
        "from": "onboarding@resend.dev",
        "to": os.getenv("RESEND_TEST_MAIL"),
        "subject": "Hello World",
        "html": "<p>Congrats on sending your <strong>first email</strong>!</p>"
    })
    
def test_resend_action():
    load_dotenv()
    
    ra = ResendAction(
            send_to=os.getenv("RESEND_TEST_MAIL"),
            api_key=os.getenv("RESEND_API_KEY"),
            subject="Hellow World!",
            body="<p>Congrats on sending your <strong>first email</strong>!</p>"
        )
    
    ra.install()
    ra.execute()
        
