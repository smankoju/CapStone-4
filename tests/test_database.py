import pytest

from app.db import database
from app.db import models


class FakeSession:
	def __init__(self) -> None:
		self.commits = 0
		self.rollbacks = 0
		self.closes = 0

	def commit(self) -> None:
		self.commits += 1

	def rollback(self) -> None:
		self.rollbacks += 1

	def close(self) -> None:
		self.closes += 1


def test_get_session_commits_and_closes_on_success(monkeypatch) -> None:
	session = FakeSession()
	monkeypatch.setattr(database, "SessionLocal", lambda: session)

	dependency = database.get_session()
	assert next(dependency) is session

	with pytest.raises(StopIteration):
		next(dependency)

	assert session.commits == 1
	assert session.rollbacks == 0
	assert session.closes == 1


def test_get_session_rolls_back_and_closes_on_exception(monkeypatch) -> None:
	session = FakeSession()
	monkeypatch.setattr(database, "SessionLocal", lambda: session)

	dependency = database.get_session()
	next(dependency)

	with pytest.raises(RuntimeError, match="request failed"):
		dependency.throw(RuntimeError("request failed"))

	assert session.commits == 0
	assert session.rollbacks == 1
	assert session.closes == 1


def test_orm_models_are_registered_with_expected_columns() -> None:
	assert set(database.Base.metadata.tables) == {"devices", "alerts"}
	assert list(models.DeviceRow.__table__.columns.keys()) == [
		"device_id",
		"name",
		"device_type",
		"ip_address",
		"status",
	]
	assert list(models.AlertRow.__table__.columns.keys()) == [
		"id",
		"device_id",
		"message",
		"timestamp",
	]