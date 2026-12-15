def test_postgres_volume(host):
    assert host.file("/var/lib/postgresql/data/PG_VERSION").content_string.strip() == "16"
