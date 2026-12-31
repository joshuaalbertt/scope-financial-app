import 'dart:convert';

import 'package:flutter/material.dart';
import 'api.dart';
import 'money.dart';

enum Screen {
  welcome,
  login,
  register,
  recover,
  backup,
  spaces,
  create,
  join,
  members,
  invite,
  code,
}

class Access extends StatefulWidget {
  const Access({super.key, this.api});
  final ScopeApi? api;
  @override
  State<Access> createState() => _AccessState();
}

class _AccessState extends State<Access> with WidgetsBindingObserver {
  late final api = widget.api ?? ScopeApi();
  Screen page = Screen.welcome;
  final fields = <String, TextEditingController>{};
  bool busy = false;
  bool shared = true;
  bool editor = false;
  bool hidden = true;
  String? error;
  String? secret;
  String? draftKey, lastPayload;
  List<Json> spaces = [];
  List<Json> members = [];
  Json? workspace;
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    run(() async {
      await api.restore();
      if (api.authenticated) await refresh();
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed &&
        api.authenticated &&
        !busy &&
        (page == Screen.members || page == Screen.spaces)) {
      run(refresh);
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    for (final f in fields.values) {
      f.dispose();
    }
    api.close();
    super.dispose();
  }

  void go(Screen next) {
    if (!mounted) return;
    FocusScope.of(context).unfocus();
    for (final f in fields.values) {
      f.clear();
    }
    setState(() {
      page = next;
      error = null;
      hidden = true;
      draftKey = null;
      lastPayload = null;
      if (next != Screen.backup && next != Screen.code) secret = null;
      if (next == Screen.welcome || next == Screen.login) {
        spaces = [];
        members = [];
        workspace = null;
      }
    });
  }

  Future<void> run(Future<void> Function() task) async {
    if (busy || !mounted) return;
    setState(() {
      busy = true;
      error = null;
    });
    try {
      await task();
    } on ApiError catch (e) {
      if (e.code == 'invalid_session' || e.code == 'authentication_required') {
        go(Screen.login);
      }
      if (e.code == 'not_found' && api.authenticated) {
        workspace = null;
        members = [];
        spaces = [];
        go(Screen.spaces);
      }
      error =
          const {
            'invalid_credentials': 'Check your email and password.',
            'invalid_session': 'Your session expired. Sign in again.',
            'invalid_invitation':
                'This invitation is invalid, expired or already used.',
            'invalid_recovery': 'Check your email and recovery code.',
            'already_joined': 'You already belong to this workspace.',
            'conflict': 'That email or username is already in use.',
            'too_many_attempts': 'Too many attempts. Try again in 10 minutes.',
            'invalid_input': 'Check your fields and try again.',
            'not_found': 'Access changed. Refresh your workspaces.',
            'https_required': 'Set an HTTPS address for this instance.',
          }[e.code] ??
          'Request unsuccessful. Refresh and try again.';
    } catch (_) {
      error = 'Could not confirm the result. Check your connection and retry.';
    } finally {
      if (mounted) {
        setState(() {
          busy = false;
        });
      }
    }
  }

  Future<void> refresh() async {
    final list = await api.call('/workspaces') as List;
    spaces = list.cast<Json>();
    workspace = null;
    members = [];
    go(Screen.spaces);
  }

  // A successful write must not be submitted again when only the list refresh fails.
  Future<void> showWorkspaces() async {
    spaces = [];
    members = [];
    workspace = null;
    go(Screen.spaces);
    await refresh();
  }

  Future<void> open(Json w) async {
    final list = await api.call('/workspaces/${w["id"]}/memberships') as List;
    members = list.cast<Json>();
    workspace = w;
    go(Screen.members);
  }

  String value(String k) => fields[k]!.text.trim();
  Future<void> submit() async {
    switch (page) {
      case Screen.login:
      case Screen.register:
      case Screen.recover:
        final registering = page == Screen.register;
        final recovering = page == Screen.recover;
        final data = <String, dynamic>{
          'email': value('Email'),
          (recovering ? 'new_password' : 'password'): fields['Password']!.text,
          if (recovering) 'recovery_code': value('Recovery code'),
          if (registering) ...{
            'display_name': value('Display name'),
            'username': value('Username'),
            'invitation_token': value('Registration token'),
          },
        };
        final result = await api.call('/auth/${page.name}', data: data);
        if (result['recovery_code'] != null) {
          secret = result['recovery_code'];
          go(Screen.backup);
          if (registering) await api.remember(result['access_token']);
        } else {
          await api.remember(result['access_token']);
          await showWorkspaces();
        }
      case Screen.backup:
        if (api.authenticated) {
          await refresh();
        } else {
          go(Screen.login);
        }
      case Screen.create:
        final data = {
          'name': value('Workspace name'),
          'kind': shared ? 'shared' : 'private',
          'currency': value('Currency').toUpperCase(),
          'timezone': value('Time zone'),
          'opening_balance': value('Opening balance'),
        };
        final payload = jsonEncode(data);
        if (lastPayload != payload) {
          lastPayload = payload;
          draftKey = newKey();
        }
        await api.call('/workspaces', data: data, key: draftKey);
        await showWorkspaces();
      case Screen.join:
        await api.call(
          '/workspace-invitations/redeem',
          data: {'code': value('Invitation code')},
        );
        await showWorkspaces();
      case Screen.invite:
        final result = await api.call(
          '/workspaces/${workspace!["id"]}/invitations',
          data: {'role': editor ? 'editor' : 'viewer'},
        );
        secret = result['code'];
        go(Screen.code);
      case Screen.code:
        await open(workspace!);
      default:
        break;
    }
  }

  Widget field(
    String label, {
    String? initial,
    bool password = false,
    TextInputType? type,
    String? hint,
    bool sensitive = false,
  }) {
    final c = fields.putIfAbsent(
      label,
      () => TextEditingController(text: initial),
    );
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: TextField(
        key: ValueKey(label),
        controller: c,
        enabled: !busy,
        keyboardType: type,
        onChanged: (label == 'Currency' || label == 'Opening balance')
            ? (_) => setState(() {})
            : null,
        obscureText: password && hidden,
        autocorrect: false,
        enableSuggestions: !sensitive && !password,
        decoration: InputDecoration(
          labelText: label,
          helperText: hint,
          helperMaxLines: 3,
          suffixIcon: password
              ? IconButton(
                  tooltip: hidden ? 'Show password' : 'Hide password',
                  onPressed: () => setState(() => hidden = !hidden),
                  icon: Icon(
                    hidden
                        ? Icons.visibility_outlined
                        : Icons.visibility_off_outlined,
                  ),
                )
              : null,
        ),
      ),
    );
  }

  void startCreate() {
    go(Screen.create);
    for (final item in {
      'Currency': 'IDR',
      'Time zone': 'Asia/Jakarta',
      'Opening balance': '0',
    }.entries) {
      fields.putIfAbsent(item.key, TextEditingController.new).text = item.value;
    }
    shared = true;
  }

  void back() {
    switch (page) {
      case Screen.register:
      case Screen.recover:
        go(Screen.login);
      case Screen.create:
      case Screen.join:
      case Screen.members:
        go(Screen.spaces);
      case Screen.invite:
        go(Screen.members);
      case Screen.login:
        go(Screen.welcome);
      default:
        break;
    }
  }

  Widget link(String label, VoidCallback action) =>
      TextButton(onPressed: busy ? null : action, child: Text(label));
  Widget primary(String label, VoidCallback action) =>
      FilledButton(onPressed: busy ? null : action, child: Text(label));
  Widget heading(String text) => Padding(
    padding: const EdgeInsets.only(bottom: 20),
    child: Text(
      text,
      style: const TextStyle(
        fontSize: 29,
        letterSpacing: -1,
        fontWeight: FontWeight.w600,
      ),
    ),
  );
  Widget note(String text) => Padding(
    padding: const EdgeInsets.only(bottom: 22),
    child: Text(text, style: const TextStyle(height: 1.5)),
  );

  Widget preview(
    IconData icon,
    String contextName,
    String label,
    String amount,
    double progress,
  ) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        children: [
          Row(
            children: [
              Icon(icon, size: 19),
              const SizedBox(width: 10),
              Expanded(
                child: Text(contextName, style: const TextStyle(fontSize: 12)),
              ),
            ],
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(child: Text(label)),
              Text(amount, style: const TextStyle(fontWeight: FontWeight.w600)),
            ],
          ),
          const SizedBox(height: 12),
          LinearProgressIndicator(
            value: progress,
            borderRadius: BorderRadius.circular(4),
            backgroundColor: Theme.of(
              context,
            ).dividerColor.withValues(alpha: 0.12),
          ),
        ],
      ),
    );
  }

  Widget welcome() {
    final ink = Theme.of(context).colorScheme.primary;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Row(
          children: [
            Image.asset('assets/split.png', color: ink, height: 31),
            const SizedBox(width: 6),
            const Text(
              'Scope',
              style: TextStyle(
                fontSize: 26,
                letterSpacing: -1,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 42),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Your money,\nin focus.',
                style: TextStyle(
                  fontSize: 42,
                  height: 1.08,
                  letterSpacing: -2,
                  fontWeight: FontWeight.w500,
                ),
              ),
              const SizedBox(height: 18),
              Text(
                'Track your spending and plan shared goals together.',
                style: TextStyle(
                  fontSize: 16,
                  height: 1.45,
                  color: ink.withValues(alpha: .74),
                ),
              ),
            ],
          ),
        ),
        DecoratedBox(
          decoration: BoxDecoration(
            border: Border.all(color: ink.withValues(alpha: .16)),
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(
            children: [
              preview(
                Icons.restaurant_outlined,
                'Personal · Food',
                'Budget left',
                'Rp850.000',
                .35,
              ),
              const Divider(height: 1, indent: 16, endIndent: 16),
              preview(
                Icons.flight_takeoff,
                'Together · Bali trip',
                'Saved',
                'Rp1.000.000',
                .27,
              ),
            ],
          ),
        ),
        if (error != null) warning(),
        Padding(
          padding: const EdgeInsets.only(top: 32),
          child: primary(
            api.authenticated ? 'Reload workspaces' : 'Get started',
            () => api.authenticated ? run(refresh) : go(Screen.login),
          ),
        ),
      ],
    );
  }

  Widget warning() => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    child: Text(
      error!,
      style: TextStyle(color: Theme.of(context).colorScheme.error),
    ),
  );
  Widget choice(bool selected, String one, String two) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 20),
      child: SegmentedButton<bool>(
        segments: [
          ButtonSegment(value: true, label: Text(one)),
          ButtonSegment(value: false, label: Text(two)),
        ],
        selected: {selected},
        onSelectionChanged: busy
            ? null
            : (v) => setState(() {
                if (page == Screen.create) {
                  shared = v.first;
                } else {
                  editor = v.first;
                }
              }),
      ),
    );
  }

  List<Widget> content() {
    switch (page) {
      case Screen.login:
      case Screen.register:
      case Screen.recover:
        final register = page == Screen.register;
        final recover = page == Screen.recover;
        return [
          heading(
            register
                ? 'Create account'
                : recover
                ? 'Recover account'
                : 'Welcome back',
          ),
          if (register) ...[
            note(
              'Use the registration token from your instance administrator.',
            ),
            field('Registration token', sensitive: true),
            field('Display name'),
            field(
              'Username',
              hint: '3–40 letters, numbers, underscores, dots or hyphens.',
            ),
          ],
          if (recover)
            note(
              'Your single-use recovery code resets your password and signs out every device.',
            ),
          field('Email', type: TextInputType.emailAddress),
          if (recover) field('Recovery code', sensitive: true),
          field(
            'Password',
            password: true,
            hint: register || recover ? 'Use at least 10 characters.' : null,
          ),
          if (page == Screen.login) ...[
            link('Forgot password?', () => go(Screen.recover)),
            link('Create account', () => go(Screen.register)),
          ],
        ];
      case Screen.backup:
      case Screen.code:
        return [
          heading(
            page == Screen.backup
                ? 'Save your recovery code'
                : 'Invitation code',
          ),
          note(
            page == Screen.backup
                ? 'Save this code privately. You will only see it once.'
                : 'Share this code privately. It expires in 10 minutes and works once.',
          ),
          SelectableText(
            secret!,
            style: TextStyle(
              fontSize: page == Screen.code ? 36 : 20,
              fontWeight: FontWeight.w600,
            ),
          ),
        ];
      case Screen.spaces:
        return [
          heading('Workspaces'),
          if (spaces.isEmpty && !busy && error == null)
            note(
              'Create a workspace for one account or join a shared workspace.',
            ),
          for (final w in spaces)
            Card(
              elevation: 0,
              child: ListTile(
                contentPadding: const EdgeInsets.all(14),
                title: Text(w['name']),
                subtitle: Text(
                  '${w["kind"]} · ${w["role"]}\n${displayMoney(w["currency"], w["balance"])}',
                ),
                trailing: const Icon(Icons.chevron_right),
                onTap: busy ? null : () => run(() => open(w)),
              ),
            ),
          link('Refresh', () => run(refresh)),
          link(
            'Sign out',
            () => run(() async {
              try {
                await api.call('/auth/logout', data: {});
              } finally {
                await api.forget();
                go(Screen.login);
              }
            }),
          ),
        ];
      case Screen.create:
        return [
          heading('Create workspace'),
          field('Workspace name'),
          choice(shared, 'Shared', 'Private'),
          field('Currency'),
          field('Time zone'),
          field(
            'Opening balance',
            type: const TextInputType.numberWithOptions(decimal: true),
            hint:
                displayMoney(
                  value('Currency').toUpperCase(),
                  value('Opening balance'),
                ) ??
                'Check currency and amount. Use a decimal point and up to two decimal places.',
          ),
          note(
            'Your starting balance belongs to you. It can be zero and does not count as income. Currency locks after saving.',
          ),
        ];
      case Screen.join:
        return [
          heading('Join workspace'),
          note('Enter the six-digit code from the workspace owner.'),
          field('Invitation code', type: TextInputType.number, sensitive: true),
        ];
      case Screen.members:
        final w = workspace!;
        return [
          heading(w['name']),
          note('Cash balance · ${displayMoney(w["currency"], w["balance"])}'),
          for (final m in members)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Wrap(
                alignment: WrapAlignment.spaceBetween,
                crossAxisAlignment: WrapCrossAlignment.center,
                spacing: 12,
                runSpacing: 6,
                children: [
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        m['display_name'],
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      Text(
                        '${m["role"]} · ${m["status"]}',
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ],
                  ),
                  Text(
                    displayMoney(w['currency'], m['balance'])!,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ],
              ),
            ),
          if (w['kind'] == 'shared' && w['role'] == 'owner')
            link('Invite member', () {
              editor = false;
              go(Screen.invite);
            }),
        ];
      case Screen.invite:
        return [
          heading('Invite member'),
          choice(editor, 'Editor', 'Viewer'),
          note(
            editor
                ? 'Editors start with no grants. The owner assigns permissions separately.'
                : 'Viewers have read-only access.',
          ),
        ];
      default:
        return [];
    }
  }

  @override
  Widget build(BuildContext context) {
    final canBack = ![
      Screen.welcome,
      Screen.spaces,
      Screen.backup,
      Screen.code,
    ].contains(page);
    final label = const {
      Screen.login: 'Sign in',
      Screen.recover: 'Reset password',
      Screen.register: 'Create account',
      Screen.backup: 'I saved my code',
      Screen.create: 'Create workspace',
      Screen.join: 'Join workspace',
      Screen.invite: 'Generate code',
      Screen.code: 'Done',
    }[page];
    return PopScope(
      canPop: !canBack && !busy && page != Screen.backup && page != Screen.code,
      onPopInvokedWithResult: (didPop, result) {
        if (!didPop && !busy) back();
      },
      child: Scaffold(
        body: SafeArea(
          child: LayoutBuilder(
            builder: (context, bounds) {
              return SingleChildScrollView(
                key: ValueKey(page),
                padding: const EdgeInsets.all(24),
                child: ConstrainedBox(
                  constraints: BoxConstraints(
                    minHeight: (bounds.maxHeight - 48).clamp(
                      0.0,
                      double.infinity,
                    ),
                  ),
                  child: page == Screen.welcome
                      ? welcome()
                      : Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                if (canBack)
                                  Align(
                                    alignment: Alignment.centerLeft,
                                    child: BackButton(
                                      onPressed: busy ? () {} : back,
                                    ),
                                  ),
                                if (busy) const LinearProgressIndicator(),
                                const SizedBox(height: 14),
                                ...content(),
                                if (error != null) warning(),
                              ],
                            ),
                            Padding(
                              padding: const EdgeInsets.only(top: 24),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: [
                                  if (page == Screen.spaces) ...[
                                    link(
                                      'Join with code',
                                      () => go(Screen.join),
                                    ),
                                    primary('Create workspace', startCreate),
                                  ],
                                  if (page == Screen.members)
                                    primary('Done', () => run(refresh)),
                                  if (label != null)
                                    primary(label, () => run(submit)),
                                ],
                              ),
                            ),
                          ],
                        ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}
