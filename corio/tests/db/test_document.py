import beanie
import pytest
from pymongo.errors import ConfigurationError

from corio.db.document import Client


class Note(beanie.Document):
    """

    Stub document model for client construction.

    """


PASSWORD = 'p@ss:w/rd#ünïcode'


def credentials_of(client: Client):
    return client.client.options.pool_options._credentials


def test_client_without_credentials_leaves_the_connection_unauthenticated():
    client = Client('library', documents=[Note])

    assert client.client_options == dict(tz_aware=True, tls=True)
    assert credentials_of(client) is None


def test_credentials_are_handed_to_the_driver_verbatim():
    client = Client('library', username='ada', password=PASSWORD, documents=[Note])

    assert client.client_options == dict(tz_aware=True, tls=True)

    credentials = credentials_of(client)
    assert (credentials.username, credentials.password) == ('ada', PASSWORD)
    assert credentials.mechanism == 'DEFAULT'


def test_credentials_stay_out_of_public_state():
    client = Client('library', username='ada', password=PASSWORD, auth_source='auth_db')

    assert PASSWORD not in vars(client).values()
    assert 'password' not in client.client_options
    assert 'username' not in client.client_options
    assert PASSWORD not in client.uri
    assert PASSWORD not in repr(client)
    assert PASSWORD not in repr(client.client)


def test_auth_source_selects_the_authentication_database():
    client = Client('library', username='ada', password=PASSWORD, auth_source='auth_db')

    assert credentials_of(client).source == 'auth_db'


def test_without_auth_source_the_driver_falls_back_to_admin():
    client = Client('library', username='ada', password=PASSWORD)

    assert credentials_of(client).source == 'admin'


def test_username_without_a_password_is_rejected_by_the_driver():
    with pytest.raises(ConfigurationError):
        Client('library', username='ada')


def test_password_without_a_username_is_rejected_by_the_driver():
    with pytest.raises(ConfigurationError):
        Client('library', password=PASSWORD)


@pytest.mark.asyncio
async def test_connect_forwards_the_authenticated_database_to_beanie(monkeypatch):
    client = Client('library', username='ada', password=PASSWORD, auth_source='auth_db', documents=[Note])
    seen = {}

    async def init_beanie(database, document_models):
        seen['database'] = database
        seen['document_models'] = document_models

    monkeypatch.setattr(beanie, 'init_beanie', init_beanie)
    await client.connect()

    assert seen['document_models'] == [Note]
    assert seen['database'].name == 'library'

    credentials = seen['database'].client.options.pool_options._credentials
    assert (credentials.username, credentials.password, credentials.source) == ('ada', PASSWORD, 'auth_db')
