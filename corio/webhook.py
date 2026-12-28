from corio import env, Constants
from corio.https import client


def notify(title: str, body: str, url: str | None = None) -> None:
    """

    Send simple debug notification

    """
    url = url or env.get(Constants.WEBHOOK_URL_NOTIFY_KEY)
    client.post(url, json=dict(title=title, body=body))
