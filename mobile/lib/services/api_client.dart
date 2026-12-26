import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../config.dart';

class ApiClient {
  static Future<http.Response> request(
    String path, {
    String method = 'GET',
    Map<String, dynamic>? body,
  }) async {
    final p = await SharedPreferences.getInstance();
    final uri = Uri.parse('${p.getString('server') ?? defaultServer}$path');
    final headers = {
      'Authorization': 'Bearer ${p.getString('token')}',
      'Content-Type': 'application/json',
    };
    const timeout = Duration(seconds: 20);
    late final http.Response response;
    if (method == 'DELETE') {
      response = await http.delete(uri, headers: headers).timeout(timeout);
    } else if (body != null || method == 'POST') {
      response = await http
          .post(uri, headers: headers, body: jsonEncode(body ?? {}))
          .timeout(timeout);
    } else {
      response = await http.get(uri, headers: headers).timeout(timeout);
    }
    if (response.statusCode >= 400) {
      final decoded = jsonDecode(response.body);
      throw Exception(decoded['error'] ?? 'Server xatosi');
    }
    return response;
  }

  static Future<List<dynamic>> getCapabilities() async {
    final res = await request('/capabilities');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<List<dynamic>> getTools() async {
    final res = await request('/tools');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<List<dynamic>> getMemory() async {
    final res = await request('/memory');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<void> saveMemory(
    String key,
    String value, {
    String kind = 'preference',
  }) async {
    await request(
      '/memory',
      method: 'POST',
      body: {'key': key, 'value': value, 'kind': kind},
    );
  }

  static Future<void> deleteMemory(int id) async {
    await request('/memory/$id', method: 'DELETE');
  }

  static Future<List<dynamic>> getNotifications() async {
    final res = await request('/notifications');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<Map<String, dynamic>> getUsage() async {
    final res = await request('/usage');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> getCrawlerSettings() async {
    final res = await request('/crawler-settings');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> getSettings() async {
    final res = await request('/settings');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> getSettingsSchema() async {
    final res = await request('/settings/schema');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> updateSettings(
    Map<String, dynamic> settings,
  ) async {
    final res = await request('/settings', method: 'POST', body: settings);
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> resetSettings({String? section}) async {
    final res = await request(
      '/settings/reset',
      method: 'POST',
      body: {'section': ?section},
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> updateCrawlerSettings(
    Map<String, int> settings,
  ) async {
    final res = await request(
      '/crawler-settings',
      method: 'POST',
      body: settings,
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> getTokenSettings() async {
    final res = await request('/token-settings');
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> updateTokenSettings(
    Map<String, int> settings,
  ) async {
    final res = await request(
      '/token-settings',
      method: 'POST',
      body: settings,
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<Map<String, dynamic>> chat(String message) async {
    final res = await request(
      '/chat',
      method: 'POST',
      body: {'message': message},
    );
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  static Future<List<dynamic>> getTasks() async {
    final res = await request('/tasks');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<List<dynamic>> getResults() async {
    final res = await request('/results');
    return jsonDecode(res.body) as List<dynamic>;
  }

  static Future<void> createTask(
    String query,
    int intervalHours, {
    String capability = 'web_search',
  }) async {
    await request(
      '/tasks',
      method: 'POST',
      body: {
        'query': query,
        'capability': capability,
        'interval_hours': intervalHours,
      },
    );
  }

  static Future<void> deleteTask(int taskId) async {
    await request('/tasks/$taskId', method: 'DELETE');
  }

  static Future<void> taskAction(int taskId, String action) async {
    await request('/tasks/$taskId/$action', method: 'POST', body: {});
  }
}
