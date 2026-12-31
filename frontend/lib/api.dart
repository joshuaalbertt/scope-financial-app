import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

typedef Json = Map<String, dynamic>;

class ApiError implements Exception {
  const ApiError(this.code);
  final String code;
}

String newKey() {
  final rng = Random.secure();
  final bytes = List.generate(16, (_) => rng.nextInt(256));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  final hex = bytes.map((n) => n.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

class ScopeApi {
  ScopeApi({
    http.Client? client,
    this.base = const String.fromEnvironment(
      'SCOPE_API',
      defaultValue: 'http://10.0.2.2:8000',
    ),
  }) : _http = client ?? http.Client();
  final String base;
  final http.Client _http;
  final _storage = const FlutterSecureStorage();
  String? _session;
  String get _key => 'scope.${base64Url.encode(utf8.encode(base))}';
  bool get authenticated => _session != null;
  Future<void> restore() async {
    _session = await _storage.read(key: _key);
  }

  Future<void> forget() async {
    _session = null;
    await _storage.delete(key: _key);
  }

  Future<void> remember(String value) async {
    await _storage.write(key: _key, value: value);
    _session = value;
  }

  void close() => _http.close();
  Future<dynamic> call(
    String path, {
    Json? data,
    String? key,
    String? method,
  }) async {
    final uri = Uri.parse(base).resolve('/api/v1$path');
    if (uri.scheme != 'https' &&
        !(kDebugMode &&
            uri.scheme == 'http' &&
            ['10.0.2.2', '127.0.0.1', 'localhost'].contains(uri.host))) {
      throw const ApiError('https_required');
    }
    final req = http.Request(method ?? (data == null ? 'GET' : 'POST'), uri)
      ..followRedirects = false;
    req.headers.addAll({
      'Content-Type': 'application/json',
      if (_session != null) 'Authorization': 'Bearer $_session',
      'Idempotency-Key': ?key,
    });
    if (data != null) req.bodyBytes = utf8.encode(jsonEncode(data));
    final response = await _http
        .send(req)
        .then(http.Response.fromStream)
        .timeout(const Duration(seconds: 15));
    final body = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode < 200 || response.statusCode >= 300) {
      if (response.statusCode == 401 && authenticated) await forget();
      throw ApiError(body['code'] ?? 'failed');
    }
    return body;
  }
}
