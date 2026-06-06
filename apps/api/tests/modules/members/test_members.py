"""End-to-end tests for the team module: members, invites, role rules.

These bypass the conftest's auth overrides by spinning up a fresh app and
hitting the real auth pipeline — every action runs as a freshly-registered
user with whatever role the test set up. This is the only way to exercise
role-based authorization properly; with the conftest overrides the
``test_user`` is a superuser and every check passes trivially.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import create_app


@pytest.fixture
def fresh_client(db) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_db] = lambda: db
    return TestClient(application, raise_server_exceptions=True)


def _register(client: TestClient, email: str, password: str = "password123") -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": email.split("@")[0]},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_business(client: TestClient, token: str, name: str = "Acme") -> str:
    resp = client.post(
        "/api/v1/businesses",
        json={"name": name, "slug": f"acme-{uuid.uuid4().hex[:6]}"},
        headers=_headers(token),
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


# ── Member listing ───────────────────────────────────────────────────────


def test_owner_can_list_members(fresh_client):
    owner = _register(fresh_client, "owner@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    resp = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner["access_token"]),
    )
    assert resp.status_code == 200
    members = resp.json()
    assert len(members) == 1
    assert members[0]["email"] == "owner@example.com"
    assert members[0]["role"] == "owner"


def test_non_member_cannot_list_members(fresh_client):
    owner = _register(fresh_client, "o@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    outsider = _register(fresh_client, "out@example.com")
    resp = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(outsider["access_token"]),
    )
    assert resp.status_code == 403


# ── Add by email ─────────────────────────────────────────────────────────


def test_owner_can_add_member_by_email(fresh_client):
    owner = _register(fresh_client, "owner1@example.com")
    member_user = _register(fresh_client, "member1@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    resp = fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "member1@example.com", "role": "member"},
        headers=_headers(owner["access_token"]),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["email"] == "member1@example.com"
    assert body["role"] == "member"

    # The newly-added user can now access the business.
    me = fresh_client.get(
        "/api/v1/me", headers=_headers(member_user["access_token"])
    ).json()
    assert business_id in {m["business_id"] for m in me["memberships"]}


def test_member_cannot_add_others(fresh_client):
    owner = _register(fresh_client, "owner2@example.com")
    member = _register(fresh_client, "member2@example.com")
    _register(fresh_client, "bystander@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "member2@example.com", "role": "member"},
        headers=_headers(owner["access_token"]),
    )

    resp = fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "bystander@example.com", "role": "member"},
        headers=_headers(member["access_token"]),
    )
    assert resp.status_code == 403


def test_admin_cannot_assign_owner_role(fresh_client):
    owner = _register(fresh_client, "owner3@example.com")
    admin = _register(fresh_client, "admin3@example.com")
    target = _register(fresh_client, "target3@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "admin3@example.com", "role": "admin"},
        headers=_headers(owner["access_token"]),
    )

    resp = fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "target3@example.com", "role": "owner"},
        headers=_headers(admin["access_token"]),
    )
    # Acting role (admin) cannot assign a role above itself (owner).
    assert resp.status_code == 403
    _ = target  # silence "unused" linter


def test_add_unknown_email_returns_404(fresh_client):
    owner = _register(fresh_client, "owner4@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    resp = fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "ghost@example.com", "role": "member"},
        headers=_headers(owner["access_token"]),
    )
    assert resp.status_code == 404


# ── Role + removal rules ─────────────────────────────────────────────────


def test_cannot_demote_last_owner(fresh_client):
    owner = _register(fresh_client, "soleowner@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    members = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner["access_token"]),
    ).json()
    membership_id = members[0]["membership_id"]

    resp = fresh_client.patch(
        f"/api/v1/businesses/{business_id}/members/{membership_id}",
        json={"role": "admin"},
        headers=_headers(owner["access_token"]),
    )
    assert resp.status_code == 422


def test_cannot_remove_last_owner(fresh_client):
    owner = _register(fresh_client, "soleowner2@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    members = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner["access_token"]),
    ).json()
    membership_id = members[0]["membership_id"]

    resp = fresh_client.delete(
        f"/api/v1/businesses/{business_id}/members/{membership_id}",
        headers=_headers(owner["access_token"]),
    )
    assert resp.status_code == 422


def test_admin_cannot_modify_owner(fresh_client):
    owner = _register(fresh_client, "owner5@example.com")
    admin = _register(fresh_client, "admin5@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "admin5@example.com", "role": "admin"},
        headers=_headers(owner["access_token"]),
    )

    members = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner["access_token"]),
    ).json()
    owner_mem = next(m for m in members if m["role"] == "owner")

    resp = fresh_client.patch(
        f"/api/v1/businesses/{business_id}/members/{owner_mem['membership_id']}",
        json={"role": "member"},
        headers=_headers(admin["access_token"]),
    )
    assert resp.status_code == 403


def test_member_can_self_leave(fresh_client):
    owner = _register(fresh_client, "owner6@example.com")
    member = _register(fresh_client, "member6@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "member6@example.com", "role": "member"},
        headers=_headers(owner["access_token"]),
    )

    members = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner["access_token"]),
    ).json()
    member_mem = next(m for m in members if m["email"] == "member6@example.com")

    resp = fresh_client.delete(
        f"/api/v1/businesses/{business_id}/members/{member_mem['membership_id']}",
        headers=_headers(member["access_token"]),
    )
    assert resp.status_code == 204

    # Member can no longer reach the business.
    me = fresh_client.get(
        "/api/v1/me", headers=_headers(member["access_token"])
    ).json()
    assert business_id not in {m["business_id"] for m in me["memberships"]}


# ── Invites ──────────────────────────────────────────────────────────────


def test_owner_can_create_and_redeem_invite(fresh_client):
    owner = _register(fresh_client, "ownerinv@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])

    create = fresh_client.post(
        f"/api/v1/businesses/{business_id}/invites",
        json={"role": "member", "expires_in_days": 7, "max_uses": 1},
        headers=_headers(owner["access_token"]),
    )
    assert create.status_code == 201, create.text
    code = create.json()["code"]
    assert isinstance(code, str) and len(code) >= 16

    invitee = _register(fresh_client, "invitee@example.com")
    redeem = fresh_client.post(
        "/api/v1/invites/redeem",
        json={"code": code},
        headers=_headers(invitee["access_token"]),
    )
    assert redeem.status_code == 201, redeem.text
    body = redeem.json()
    assert body["business_id"] == business_id
    assert body["role"] == "member"

    # Used once → second redeem fails.
    other = _register(fresh_client, "other@example.com")
    second = fresh_client.post(
        "/api/v1/invites/redeem",
        json={"code": code},
        headers=_headers(other["access_token"]),
    )
    assert second.status_code == 422


def test_invite_list_does_not_leak_code(fresh_client):
    owner = _register(fresh_client, "ownerlist@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/invites",
        json={"role": "member"},
        headers=_headers(owner["access_token"]),
    )

    listing = fresh_client.get(
        f"/api/v1/businesses/{business_id}/invites",
        headers=_headers(owner["access_token"]),
    )
    assert listing.status_code == 200
    for invite in listing.json():
        assert "code" not in invite
        assert "code_hash" not in invite


def test_revoked_invite_cannot_be_redeemed(fresh_client):
    owner = _register(fresh_client, "ownerrev@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    create = fresh_client.post(
        f"/api/v1/businesses/{business_id}/invites",
        json={"role": "member"},
        headers=_headers(owner["access_token"]),
    )
    invite_id = create.json()["id"]
    code = create.json()["code"]

    revoke = fresh_client.delete(
        f"/api/v1/businesses/{business_id}/invites/{invite_id}",
        headers=_headers(owner["access_token"]),
    )
    assert revoke.status_code == 204

    invitee = _register(fresh_client, "invitee2@example.com")
    resp = fresh_client.post(
        "/api/v1/invites/redeem",
        json={"code": code},
        headers=_headers(invitee["access_token"]),
    )
    assert resp.status_code == 422


def test_register_with_invite_code_grants_membership(fresh_client):
    owner = _register(fresh_client, "ownerreg@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    create = fresh_client.post(
        f"/api/v1/businesses/{business_id}/invites",
        json={"role": "admin", "max_uses": 1},
        headers=_headers(owner["access_token"]),
    )
    code = create.json()["code"]

    resp = fresh_client.post(
        "/api/v1/auth/register",
        json={
            "email": "joiner@example.com",
            "password": "password123",
            "full_name": "Joiner",
            "invite_code": code,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["memberships"]
    assert body["memberships"][0]["business_id"] == business_id
    assert body["memberships"][0]["role"] == "admin"


def test_invalid_invite_code_on_register_rolls_back_user(fresh_client):
    resp = fresh_client.post(
        "/api/v1/auth/register",
        json={
            "email": "shouldnotexist@example.com",
            "password": "password123",
            "invite_code": "this-code-does-not-exist-xyz",
        },
    )
    assert resp.status_code == 404, resp.text

    # User row must not exist — the whole register is one transaction.
    login = fresh_client.post(
        "/api/v1/auth/login",
        json={"email": "shouldnotexist@example.com", "password": "password123"},
    )
    assert login.status_code == 401


def test_membership_unique_per_business_user(db, business_id, test_user):
    """The DB constraint rejects duplicate active memberships for a single
    ``(business, user)`` pair — backstop for the in-app check that could
    otherwise lose to a race between two concurrent ``add_by_email`` calls.
    """
    from sqlalchemy.exc import IntegrityError

    from app.modules.users.models import Membership

    db.add(
        Membership(
            user_id=test_user.id,
            business_id=business_id,
            role="member",
            is_active=True,
        )
    )
    db.flush()

    # Use a savepoint so the inevitable IntegrityError on the duplicate
    # insert doesn't tear down the outer transaction the conftest fixture
    # owns. The savepoint rollback is local to this assertion.
    sp = db.begin_nested()
    db.add(
        Membership(
            user_id=test_user.id,
            business_id=business_id,
            role="admin",
            is_active=True,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()
    sp.rollback()


def test_add_by_email_treats_deactivated_user_like_unknown(db, business_id):
    """A deactivated User must look like 'no user with that email' to the
    caller — exposing the deactivation would let an admin probe which
    emails correspond to dormant accounts.
    """
    from app.exceptions import NotFoundError
    from app.modules.members.service import MemberService
    from app.modules.users.models import User

    user = User(
        email="dormant@example.com",
        hashed_password="x",
        full_name="Dormant",
        is_active=False,
    )
    db.add(user)
    db.flush()

    svc = MemberService(db)
    with pytest.raises(NotFoundError, match="No user with that email"):
        svc.add_by_email(business_id, "dormant@example.com", "member")


def test_admin_cannot_readd_former_owner_as_member(fresh_client):
    """Re-activation must respect rank: an admin can't downgrade a former owner.

    Regression for the audit finding where ``add_by_email`` blindly set the
    new role on a soft-deleted Membership row even if that row used to be an
    owner. An admin shouldn't be able to silently demote an owner just
    because the owner had previously been removed.
    """
    owner_a = _register(fresh_client, "ownera@example.com")
    _register(fresh_client, "ownerb@example.com")
    admin = _register(fresh_client, "adminx@example.com")
    business_id = _create_business(fresh_client, owner_a["access_token"])

    # Promote `ownerb` to owner, then promote `adminx` to admin.
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "ownerb@example.com", "role": "owner"},
        headers=_headers(owner_a["access_token"]),
    )
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "adminx@example.com", "role": "admin"},
        headers=_headers(owner_a["access_token"]),
    )

    # Owner-A removes Owner-B (owner can remove owners as long as at least
    # one owner remains).
    members = fresh_client.get(
        f"/api/v1/businesses/{business_id}/members",
        headers=_headers(owner_a["access_token"]),
    ).json()
    ownerb_mem = next(m for m in members if m["email"] == "ownerb@example.com")
    rm = fresh_client.delete(
        f"/api/v1/businesses/{business_id}/members/{ownerb_mem['membership_id']}",
        headers=_headers(owner_a["access_token"]),
    )
    assert rm.status_code == 204

    # Admin tries to re-add Owner-B as a regular member — must be rejected,
    # otherwise the admin has effectively demoted an owner.
    resp = fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "ownerb@example.com", "role": "member"},
        headers=_headers(admin["access_token"]),
    )
    assert resp.status_code == 403


def test_member_cannot_edit_business(fresh_client):
    """Regression for the audit finding: a member without manage-team rights
    must not be able to mutate business settings via ``PATCH /businesses``.
    """
    owner = _register(fresh_client, "ownerbiz@example.com")
    member = _register(fresh_client, "memberbiz@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "memberbiz@example.com", "role": "member"},
        headers=_headers(owner["access_token"]),
    )

    rename = fresh_client.patch(
        f"/api/v1/businesses/{business_id}",
        json={"name": "Renamed By Member"},
        headers=_headers(member["access_token"]),
    )
    assert rename.status_code == 403

    deactivate = fresh_client.patch(
        f"/api/v1/businesses/{business_id}",
        json={"is_active": False},
        headers=_headers(member["access_token"]),
    )
    assert deactivate.status_code == 403


def test_admin_cannot_deactivate_business(fresh_client):
    """Admins can edit name/timezone/etc. but only owners can deactivate."""
    owner = _register(fresh_client, "ownerdeact@example.com")
    admin = _register(fresh_client, "admindeact@example.com")
    business_id = _create_business(fresh_client, owner["access_token"])
    fresh_client.post(
        f"/api/v1/businesses/{business_id}/members",
        json={"email": "admindeact@example.com", "role": "admin"},
        headers=_headers(owner["access_token"]),
    )

    # Admin can rename.
    rename = fresh_client.patch(
        f"/api/v1/businesses/{business_id}",
        json={"name": "Admin renamed"},
        headers=_headers(admin["access_token"]),
    )
    assert rename.status_code == 200

    # Admin cannot deactivate.
    deactivate = fresh_client.patch(
        f"/api/v1/businesses/{business_id}",
        json={"is_active": False},
        headers=_headers(admin["access_token"]),
    )
    assert deactivate.status_code == 403


def test_invite_redemption_is_atomic_under_concurrency(db, business_id, test_user):
    """Regression for the TOCTOU race: two concurrent redemptions for a
    single-use invite must NOT both succeed.

    We can't trigger real concurrency in a single-process test, but we can
    drive the atomic UPDATE path directly by calling ``redeem`` twice
    against the same invite. The first call must consume the only slot;
    the second must raise ``ValidationError`` even though the in-memory
    ``invite`` object was loaded before the first redemption ran.
    """
    from datetime import UTC, datetime, timedelta

    from app.exceptions import ValidationError
    from app.modules.members.models import BusinessInvite
    from app.modules.members.service import InviteService
    from app.modules.users.models import User

    other_user = User(
        email="redeemer@example.com",
        hashed_password="x",  # unused — we don't authenticate in this test
        full_name="Redeemer",
        is_active=True,
    )
    db.add(other_user)
    db.flush()

    invite = BusinessInvite(
        business_id=business_id,
        code_hash="ignored",
        role="member",
        created_by_user_id=test_user.id,
        expires_at=datetime.now(UTC) + timedelta(days=1),
        max_uses=1,
        uses_count=0,
        is_revoked=False,
    )
    db.add(invite)
    db.flush()

    svc = InviteService(db)
    # First call wins the atomic claim.
    svc.redeem(invite, test_user)
    assert invite.uses_count == 1

    # Second call sees uses_count >= max_uses at the UPDATE and bails out,
    # even though the in-memory ``invite`` ORM object was loaded before
    # the first redemption ran.
    with pytest.raises(ValidationError, match="just used"):
        svc.redeem(invite, other_user)


def test_invite_preview_shows_business(fresh_client):
    owner = _register(fresh_client, "ownerprev@example.com")
    business_id = _create_business(fresh_client, owner["access_token"], name="Preview Co")
    code = fresh_client.post(
        f"/api/v1/businesses/{business_id}/invites",
        json={"role": "member"},
        headers=_headers(owner["access_token"]),
    ).json()["code"]

    invitee = _register(fresh_client, "previewer@example.com")
    resp = fresh_client.post(
        "/api/v1/invites/preview",
        json={"code": code},
        headers=_headers(invitee["access_token"]),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["business_name"] == "Preview Co"
    assert body["role"] == "member"
