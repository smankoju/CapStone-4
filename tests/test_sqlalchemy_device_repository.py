from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceCreate, DeviceResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
	DeviceAlreadyExistsError,
	DeviceNotFoundError,
	DeviceService,
)


@pytest.fixture
def test_engine(tmp_path):
	database_path = tmp_path / "devices-test.db"
	engine = create_engine(f"sqlite:///{database_path}")
	Base.metadata.create_all(bind=engine)
	try:
		yield engine
	finally:
		engine.dispose()


@pytest.fixture
def repository_and_session(test_engine):
	with Session(test_engine) as session:
		yield SQLAlchemyDeviceRepository(session), session


@pytest.fixture
def service(repository_and_session):
	repository, _ = repository_and_session
	return DeviceService(repository)


def make_device(
	device_id: str = "router-01",
	status: str = "online",
	device_type: str = "router",
) -> DeviceCreate:
	return DeviceCreate(
		device_id=device_id,
		name=f"{device_id} device",
		device_type=device_type,
		ip_address="192.168.1.10",
		status=status,
	)


def test_device_repository_methods(repository_and_session) -> None:
	repository, session = repository_and_session
	device = DeviceResponse(
		device_id="router-01",
		name="Main router",
		device_type="router",
		ip_address="192.168.1.10",
		status="online",
	)

	assert repository.add_device(device) == device
	assert repository.get_device("router-01") == device
	assert repository.list_devices() == [device]
	assert repository.get_device("missing-device") is None

	updated_device = repository.update_status("router-01", "offline")
	assert updated_device is not None
	assert updated_device.status == "offline"
	assert repository.update_status("missing-device", "offline") is None

	alert = AlertResponse(
		device_id="router-01",
		message="Device router-01 went offline.",
		timestamp=datetime.now(timezone.utc),
	)
	assert repository.save_alert(alert) == alert
	session.commit()
	assert repository.list_alerts() == [alert]


def test_service_create_read_update_and_summary(service) -> None:
	created_device = service.register(make_device())
	service.register(make_device("switch-01", "offline", "switch"))

	assert service.get_device("router-01") == created_device
	assert {device.device_id for device in service.list()} == {
		"router-01",
		"switch-01",
	}
	updated_device = service.update_status("router-01", "offline")
	assert updated_device.status == "offline"

	summary = service.get_device_summary()
	assert summary.total_devices == 2
	assert summary.online_count == 0
	assert summary.offline_count == 2
	assert summary.device_types == ["router", "switch"]


def test_service_duplicate_registration_raises(service) -> None:
	service.register(make_device())

	with pytest.raises(DeviceAlreadyExistsError):
		service.register(make_device())


def test_service_missing_device_errors(service) -> None:
	with pytest.raises(DeviceNotFoundError):
		service.get_device("missing-device")
	with pytest.raises(DeviceNotFoundError):
		service.update_status("missing-device", "offline")


def test_online_to_offline_creates_one_alert_and_repeated_update_creates_none(
	service,
	repository_and_session,
) -> None:
	repository, _ = repository_and_session
	service.register(make_device())

	service.update_status("router-01", "offline")
	service.update_status("router-01", "offline")

	alerts = repository.list_alerts()
	assert len(alerts) == 1
	assert alerts[0].device_id == "router-01"
	assert "went offline" in alerts[0].message
	assert alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_request_rollback_is_atomic(test_engine, monkeypatch) -> None:
	with Session(test_engine) as seed_session:
		seed_repository = SQLAlchemyDeviceRepository(seed_session)
		seed_repository.add_device(
			DeviceResponse(
				device_id="router-01",
				name="router-01 device",
				device_type="router",
				ip_address="192.168.1.10",
				status="online",
			)
		)
		seed_session.commit()

	monkeypatch.setattr(database, "SessionLocal", lambda: Session(test_engine))
	request_session = database.get_session()
	session = next(request_session)
	request_service = DeviceService(SQLAlchemyDeviceRepository(session))
	request_service.update_status("router-01", "offline")

	with pytest.raises(RuntimeError, match="abort request"):
		request_session.throw(RuntimeError("abort request"))

	with Session(test_engine) as verification_session:
		persisted_device = verification_session.get(DeviceRow, "router-01")
		persisted_alerts = verification_session.scalars(select(AlertRow)).all()
		assert persisted_device is not None
		assert persisted_device.status == "online"
		assert persisted_alerts == []


def test_changes_persist_across_separate_sessions(test_engine) -> None:
	with Session(test_engine) as first_session:
		first_repository = SQLAlchemyDeviceRepository(first_session)
		first_repository.add_device(
			DeviceResponse(
				device_id="router-01",
				name="router-01 device",
				device_type="router",
				ip_address="192.168.1.10",
				status="online",
			)
		)
		first_session.commit()

	with Session(test_engine) as second_session:
		second_repository = SQLAlchemyDeviceRepository(second_session)
		assert second_repository.get_device("router-01") is not None
		assert second_repository.get_device("router-01").status == "online"