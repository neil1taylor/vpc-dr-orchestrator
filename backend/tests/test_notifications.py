"""Tests for the EmailNotificationService and notification settings API endpoints."""

import json
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.services.alerting import AlertingService
from app.services.notifications import TEMPLATES, EmailNotificationService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Notification Test Account",
        ibm_cloud_account_id=f"notif-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def account_with_emails(db_session: AsyncSession) -> Account:
    acct = Account(
        name="Email Test Account",
        ibm_cloud_account_id=f"email-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
        notification_emails=json.dumps(["admin@example.com", "ops@example.com"]),
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def test_app(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="Notif Test App",
        tier="essential",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


email_service = EmailNotificationService()
alerting_service = AlertingService()


# ---------- EmailNotificationService tests ----------


@pytest.mark.asyncio
async def test_send_from_template_unknown_returns_false():
    """Sending from an unknown template name should return False."""
    result = await email_service.send_from_template(
        "nonexistent_template",
        ["test@example.com"],
    )
    assert result is False


@pytest.mark.asyncio
async def test_send_from_template_no_smtp_host_returns_false():
    """When SMTP host is not configured, sending should return False."""
    # Default test settings have smtp_host = ""
    result = await email_service.send_from_template(
        "test_email",
        ["test@example.com"],
    )
    assert result is False


@pytest.mark.asyncio
async def test_send_from_template_no_recipients_returns_false():
    """Sending with empty recipients list should return False."""
    result = await email_service.send_from_template(
        "test_email",
        [],
    )
    assert result is False


def test_all_templates_exist():
    """Verify all expected templates are defined."""
    expected_templates = [
        "rpo_violation",
        "recovery_started",
        "recovery_completed",
        "recovery_failed",
        "test_email",
        "alert_created",
        "failback_completed",
    ]
    for name in expected_templates:
        assert name in TEMPLATES, f"Template '{name}' is missing"


def test_templates_have_subject_and_body():
    """Every template should have both subject and body keys."""
    for name, template in TEMPLATES.items():
        assert "subject" in template, f"Template '{name}' missing 'subject'"
        assert "body" in template, f"Template '{name}' missing 'body'"


@pytest.mark.asyncio
async def test_send_from_template_success_with_smtp():
    """With SMTP configured, send_from_template should call aiosmtplib and return True."""
    mock_smtp = AsyncMock()
    mock_smtp.connect = AsyncMock()
    mock_smtp.login = AsyncMock()
    mock_smtp.sendmail = AsyncMock()
    mock_smtp.quit = AsyncMock()

    svc = EmailNotificationService()
    svc.smtp_host = "smtp.test.com"
    svc.smtp_port = 587
    svc.smtp_username = "user"
    svc.smtp_password = "pass"
    svc.smtp_from = "test@example.com"
    svc.smtp_use_tls = True

    with patch("app.services.notifications.aiosmtplib") as mock_aiosmtplib:
        mock_aiosmtplib.SMTP.return_value = mock_smtp
        result = await svc.send_from_template(
            "test_email",
            ["recipient@example.com"],
        )

    assert result is True
    mock_smtp.connect.assert_called_once()
    mock_smtp.login.assert_called_once_with("user", "pass")
    mock_smtp.sendmail.assert_called_once()
    mock_smtp.quit.assert_called_once()


@pytest.mark.asyncio
async def test_send_from_template_with_variables():
    """Template variables should be interpolated into subject and body."""
    mock_smtp = AsyncMock()
    mock_smtp.connect = AsyncMock()
    mock_smtp.login = AsyncMock()
    mock_smtp.sendmail = AsyncMock()
    mock_smtp.quit = AsyncMock()

    svc = EmailNotificationService()
    svc.smtp_host = "smtp.test.com"
    svc.smtp_port = 587
    svc.smtp_username = ""
    svc.smtp_password = ""
    svc.smtp_from = "test@example.com"
    svc.smtp_use_tls = False

    with patch("app.services.notifications.aiosmtplib") as mock_aiosmtplib:
        mock_aiosmtplib.SMTP.return_value = mock_smtp
        result = await svc.send_from_template(
            "recovery_completed",
            ["admin@example.com"],
            app_name="My App",
            target_region="us-east",
            duration="5m 32s",
        )

    assert result is True

    # Verify the email content contains the interpolated values
    call_args = mock_smtp.sendmail.call_args
    raw_message = call_args[0][2]  # third arg is the MIME message string
    import base64
    import email as email_mod

    msg = email_mod.message_from_string(raw_message)
    from email.header import decode_header

    decoded_subject = "".join(
        part.decode(enc or "utf-8") if isinstance(part, bytes) else part
        for part, enc in decode_header(msg["Subject"])
    )
    assert "My App" in decoded_subject
    payload = msg.get_payload(0)
    body_decoded = base64.b64decode(payload.get_payload()).decode()
    assert "My App" in body_decoded
    assert "us-east" in body_decoded
    assert "5m 32s" in body_decoded


@pytest.mark.asyncio
async def test_send_email_smtp_failure_returns_false():
    """SMTP connection failure should return False, not raise."""
    svc = EmailNotificationService()
    svc.smtp_host = "smtp.unreachable.com"
    svc.smtp_port = 587
    svc.smtp_from = "test@example.com"
    svc.smtp_use_tls = False

    with patch("app.services.notifications.aiosmtplib") as mock_aiosmtplib:
        mock_smtp = AsyncMock()
        mock_smtp.connect.side_effect = ConnectionRefusedError("Connection refused")
        mock_aiosmtplib.SMTP.return_value = mock_smtp

        result = await svc.send_from_template(
            "test_email",
            ["test@example.com"],
        )
    assert result is False


# ---------- get_account_recipients tests ----------


async def test_get_account_recipients_empty(
    db_session: AsyncSession, account: Account
):
    """Account with default notification_emails ('[]') returns empty list."""
    recipients = await email_service.get_account_recipients(account.id, db_session)
    assert recipients == []


async def test_get_account_recipients_populated(
    db_session: AsyncSession, account_with_emails: Account
):
    """Account with populated notification_emails returns the email list."""
    recipients = await email_service.get_account_recipients(
        account_with_emails.id, db_session
    )
    assert recipients == ["admin@example.com", "ops@example.com"]


async def test_get_account_recipients_nonexistent(db_session: AsyncSession):
    """Nonexistent account returns empty list."""
    recipients = await email_service.get_account_recipients(uuid.uuid4(), db_session)
    assert recipients == []


async def test_get_account_recipients_malformed_json(
    db_session: AsyncSession,
):
    """Account with malformed JSON in notification_emails returns empty list."""
    acct = Account(
        name="Malformed Account",
        ibm_cloud_account_id=f"mal-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="encrypted",
        notification_emails="not-valid-json",
    )
    db_session.add(acct)
    await db_session.flush()

    recipients = await email_service.get_account_recipients(acct.id, db_session)
    assert recipients == []


# ---------- API endpoint tests: notification settings ----------


async def test_api_get_notification_config(
    client: AsyncClient, account: Account
):
    """GET /settings/notifications/{id} returns current email config."""
    resp = await client.get(f"/api/v1/settings/notifications/{account.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert "emails" in data
    assert data["emails"] == []


async def test_api_get_notification_config_with_emails(
    client: AsyncClient, account_with_emails: Account
):
    """GET /settings/notifications/{id} returns populated emails."""
    resp = await client.get(
        f"/api/v1/settings/notifications/{account_with_emails.id}"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["emails"] == ["admin@example.com", "ops@example.com"]


async def test_api_get_notification_config_not_found(client: AsyncClient):
    """GET /settings/notifications/{id} for unknown account returns 404."""
    fake_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/settings/notifications/{fake_id}")
    assert resp.status_code == 404


async def test_api_update_notification_config(
    client: AsyncClient, account: Account
):
    """PUT /settings/notifications/{id} updates notification emails."""
    new_emails = ["newadmin@example.com", "team@example.com"]
    resp = await client.put(
        f"/api/v1/settings/notifications/{account.id}",
        json={"emails": new_emails},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["emails"] == new_emails

    # Verify persisted by fetching again
    get_resp = await client.get(f"/api/v1/settings/notifications/{account.id}")
    assert get_resp.json()["emails"] == new_emails


async def test_api_update_notification_config_empty(
    client: AsyncClient, account_with_emails: Account
):
    """PUT /settings/notifications/{id} with empty list clears emails."""
    resp = await client.put(
        f"/api/v1/settings/notifications/{account_with_emails.id}",
        json={"emails": []},
    )
    assert resp.status_code == 200
    assert resp.json()["emails"] == []


async def test_api_update_notification_config_not_found(client: AsyncClient):
    """PUT /settings/notifications/{id} for unknown account returns 404."""
    fake_id = uuid.uuid4()
    resp = await client.put(
        f"/api/v1/settings/notifications/{fake_id}",
        json={"emails": ["test@example.com"]},
    )
    assert resp.status_code == 404


# ---------- AlertingService email integration tests ----------


@patch("app.services.alerting.email_service")
async def test_alert_email_sent_for_critical(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """Creating a critical alert should trigger an email send attempt."""
    mock_email_svc.get_account_recipients = AsyncMock(return_value=["admin@example.com"])
    mock_email_svc.send_from_template = AsyncMock(return_value=True)

    alert = await alerting_service.create_alert(
        db=db_session,
        severity="critical",
        title="RPO violation: Test App",
        message="Test critical alert message",
        app_id=test_app.id,
    )
    assert alert is not None
    assert alert.severity == "critical"
    assert alert.status == "active"

    mock_email_svc.get_account_recipients.assert_called_once()
    mock_email_svc.send_from_template.assert_called_once_with(
        "alert_created",
        ["admin@example.com"],
        severity="CRITICAL",
        title="RPO violation: Test App",
        message="Test critical alert message",
    )


@patch("app.services.alerting.email_service")
async def test_alert_email_sent_for_warning(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """Creating a warning alert should also trigger email send attempt."""
    mock_email_svc.get_account_recipients = AsyncMock(return_value=["ops@example.com"])
    mock_email_svc.send_from_template = AsyncMock(return_value=True)

    alert = await alerting_service.create_alert(
        db=db_session,
        severity="warning",
        title="RPO at risk",
        message="Warning message",
        app_id=test_app.id,
    )
    assert alert is not None
    mock_email_svc.send_from_template.assert_called_once()


@patch("app.services.alerting.email_service")
async def test_alert_email_not_sent_for_info(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """Creating an info alert should NOT trigger email sending."""
    alert = await alerting_service.create_alert(
        db=db_session,
        severity="info",
        title="Snapshot completed",
        message="Info message",
        app_id=test_app.id,
    )
    assert alert is not None
    mock_email_svc.send_from_template.assert_not_called()


@patch("app.services.alerting.email_service")
async def test_alert_email_no_recipients(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """When no recipients are configured, email should not be sent."""
    mock_email_svc.get_account_recipients = AsyncMock(return_value=[])

    alert = await alerting_service.create_alert(
        db=db_session,
        severity="critical",
        title="RPO violation",
        message="Critical message",
        app_id=test_app.id,
    )
    assert alert is not None
    mock_email_svc.send_from_template.assert_not_called()


@patch("app.services.alerting.email_service")
async def test_alert_notification_sent_flag(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """When email is successfully sent, notification_sent should be set to True."""
    mock_email_svc.get_account_recipients = AsyncMock(return_value=["admin@example.com"])
    mock_email_svc.send_from_template = AsyncMock(return_value=True)

    alert = await alerting_service.create_alert(
        db=db_session,
        severity="critical",
        title="RPO violation",
        message="Critical message",
        app_id=test_app.id,
    )
    await db_session.refresh(alert)
    assert alert.notification_sent is True


@patch("app.services.alerting.email_service")
async def test_alert_notification_sent_flag_false_on_failure(
    mock_email_svc: MagicMock,
    db_session: AsyncSession,
    test_app: Application,
):
    """When email sending fails, notification_sent should remain False."""
    mock_email_svc.get_account_recipients = AsyncMock(return_value=["admin@example.com"])
    mock_email_svc.send_from_template = AsyncMock(return_value=False)

    alert = await alerting_service.create_alert(
        db=db_session,
        severity="critical",
        title="RPO violation",
        message="Critical message",
        app_id=test_app.id,
    )
    await db_session.refresh(alert)
    assert alert.notification_sent is False
