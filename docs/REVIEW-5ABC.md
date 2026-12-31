# Review Scope S01–S03

This is an early development build. Use synthetic data. The mobile shell covers entry, registration, password recovery, sign-in, workspace creation, joining, member balances, generating invitations and logout. Profile, permissions, role changes, closure, account deletion and session administration can be exercised through the API. Full feature screens, localization and device acceptance are tracked in S10–S11.

## What to review

| Stage | Where to check | Expected result |
| --- | --- | --- |
| 5A / S01 | [Migration and API tests](../backend/tests/test_foundation.py) and [CI](../.github/workflows/ci.yml) | A new SQLite database reaches 0003. A second upgrade and app restart retain the fixture. Another database starts empty. |
| 5B / S02 | [Account tests](../backend/tests/test_accounts.py) and [session tests](../backend/tests/test_credentials.py) | The registration token and recovery code each work once. Session expiry and revocation are tested separately. The last administrator cannot delete their account. |
| 5C / S03 | [Workspace tests](../backend/tests/test_workspaces.py) and [settlement tests](../backend/tests/test_settlement.py) | The original Owner keeps the Rp500,000 opening share on transfer and becomes a Viewer. If settled, they can leave. A rejoin retains the membership ID and clears old grants. |
| Flutter | [Widget tests](../frontend/test/widget_test.dart) | Get started, registration, code acknowledgement, sign-in, recovery, creating or joining a workspace, membership display and logout. The HTTP responses and secure storage are simulated. |

## Automated checks on Windows

Start in the repository root with Python 3.12. Skip environment creation and installation if the locked environment already exists.

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\ruff.exe check app tests alembic
.\.venv\Scripts\ruff.exe format --check app tests alembic
```

Tests create disposable SQLite databases, including synthetic users and settlement records. They use FastAPI's test client and do not require a running server, a phone, a provider key or credentials. Run the checks without any real account or financial data.

## Start an isolated local instance

From backend/ use a new database for review. The following environment values last for this PowerShell session. Do not reuse this temporary configuration for a deployed instance. Persist a unique, secret random key outside Git for a persistent instance. Changing the secret invalidates pending workspace codes.

```powershell
$env:SCOPE_DATABASE = Join-Path $env:TEMP ("scope-review-" + [guid]::NewGuid() + ".sqlite3")
$env:SCOPE_SECRET = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\python.exe -m app.admin init
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Use a synthetic email such as owner@example.org, a username such as demo_owner and a unique test password of 10–256 characters. Save the one-time recovery code privately. Initialization works only on an empty instance. Ctrl+C stops the server. Restart just the last command in the same shell to keep the review database and key. To promote another existing user later, use `python -m app.admin promote` in the active backend environment with current administrator credentials.

Open [health](http://127.0.0.1:8000/api/v1/health) and [API explorer](http://127.0.0.1:8000/docs). Check revision 0003. All endpoint paths below start with /api/v1. Use the Authorize control for the current bearer token. Keep generated tokens and codes out of screenshots and issue reports.

1. POST /auth/login as the initial administrator. Authorize with the returned access token. Issue a registration token via POST /admin/registration-invitations. It expires after 24 hours and works once.
2. POST /workspaces with a fresh UUID in Idempotency-Key. Generate one in PowerShell with `[guid]::NewGuid()`. Retry the same request and key to verify there is one workspace. Save its ID.
3. POST /workspaces/{w}/invitations with role editor. Record the six-digit code privately. It expires after ten minutes. Keep leading zeros.
4. Register a second synthetic user via POST /auth/register using the registration token. Switch authorization to this user's access token. Confirm GET /workspaces does not include the first account's workspaces. Use POST /workspace-invitations/redeem with the six-digit code. Verify zero initial ownership and no grants.
5. As Owner, read GET /workspaces/{w} for the current version and GET /workspaces/{w}/memberships for membership IDs. PATCH /workspaces/{w}/memberships/{m}/permissions with that version and a permissions array containing reports.view. Verify it does not grant data.export. Use a fresh version after each change.
6. Test revocation and rejoin. The former member loses access immediately. A fresh invitation restores the same membership ID with its original balance and clears old grants. Transfer the Owner role and verify the prior Owner remains a Viewer. Leaving requires settlement. For a successful departure or closure in this preview, repeat with a second workspace opened at zero. The first workspace must reject closure while its opening balance remains. Closing requires confirmation and all balances, obligations, claims and allocations to be settled.
7. On disposable accounts, test recovery, logout, device revocation and deletion. Recovery replaces the one-use code and revokes all prior sessions. An active shared Owner must transfer authority or close first. The last instance admin needs a successor. Deletion removes private data and anonymizes shared membership without erasing shared financial history.

Example create body for step 2

```json
{
  "name": "Together",
  "kind": "shared",
  "currency": "IDR",
  "timezone": "Asia/Jakarta",
  "opening_balance": "500000.00",
  "owner_share": "500000.00"
}
```

The creator is the only initial member. Omit owner_share to use the full opening balance. Other members join later. The amount can be zero. Currency locks after the opening entry. A timezone change preserves the original business date.

## Flutter preview

Use Flutter 3.41.5 with Dart 3.11.3. From frontend/ run the following.

```powershell
flutter pub get --enforce-lockfile
flutter analyze
flutter test
flutter run --dart-define=SCOPE_API=http://10.0.2.2:8000
```

For a quick walkthrough, sign in with the administrator from the isolated instance. Create a shared IDR workspace called Together with opening balance 500000. Open its member list and generate an invitation. Sign out. On the login screen, choose Create account and enter a fresh registration token from the API explorer, a synthetic identity and a unique test password. Save the recovery code, then join with the six-digit workspace code. Check that the first member has 500000.00 and the new member has 0.00. The registration token, recovery code and workspace code have separate purposes.

The run command above requires an Android emulator with the local backend running. For an Android device connected over USB, use `adb reverse tcp:8000 tcp:8000` and `flutter run --dart-define=SCOPE_API=http://127.0.0.1:8000`. HTTP is limited in the client to debug builds on local addresses. Use a trusted HTTPS origin for other configurations. iOS needs macOS, Xcode and appropriate signing. Device secure storage, permissions, installation and cross-device behavior still need physical checks.

If a Windows SDK path with spaces triggers a native-assets build error, use a space-free SDK path. For an SDK in a folder named scope-sdk under the user directory, map an unused drive letter with `subst S: "$HOME\scope-sdk"`, add `S:\flutter\bin` to the current shell PATH, run the checks and release that temporary mapping with `subst S: /D` only if you created it.

## Boundaries

- The default session lasts 30 days. Sign-in, registration, recovery and sensitive confirmation endpoints have ten-minute attempt windows. Production values and proxy configuration require review before deployment.
- The ledger, debt and goal tables introduced for settlement checks support synthetic fixtures. Their product write APIs follow in S04–S07. Extend the private-data erasure path as those records become writable.
- Swagger and the mobile shell are development entry points. No deployment, release signing, physical-device verification or production security certification is implied.
