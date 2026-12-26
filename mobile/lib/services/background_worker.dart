import 'dart:convert';

import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import '../config.dart';

bool _isQuietHours(SharedPreferences prefs, DateTime now) {
  if (!(prefs.getBool('quiet_hours_enabled') ?? false)) return false;
  final start = prefs.getString('quiet_hours_start') ?? '22:00';
  final end = prefs.getString('quiet_hours_end') ?? '07:00';
  int minutes(String value) {
    final parts = value.split(':');
    if (parts.length != 2) return -1;
    final hour = int.tryParse(parts[0]);
    final minute = int.tryParse(parts[1]);
    if (hour == null || minute == null || hour > 23 || minute > 59) return -1;
    return hour * 60 + minute;
  }

  final from = minutes(start);
  final to = minutes(end);
  if (from < 0 || to < 0 || from == to) return false;
  final current = now.hour * 60 + now.minute;
  return from < to
      ? current >= from && current < to
      : current >= from || current < to;
}

@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    try {
      final p = await SharedPreferences.getInstance();
      if (p.getString('token') == null) return true;
      final response = await http
          .get(
            Uri.parse('${p.getString('server') ?? defaultServer}/results'),
            headers: {'Authorization': 'Bearer ${p.getString('token')}'},
          )
          .timeout(const Duration(seconds: 20));
      if (response.statusCode != 200) return false;
      final results = jsonDecode(response.body) as List;
      final fresh = results
          .where((r) => (r['id'] as int) > (p.getInt('lastResult') ?? 0))
          .toList();
      if (fresh.isNotEmpty) {
        if (!(p.getBool('notifications_enabled') ?? true)) {
          await p.setInt('lastResult', results.first['id'] as int);
          return true;
        }
        if (_isQuietHours(p, DateTime.now())) {
          return true;
        }
        final allowed = fresh.where((result) {
          final changed = result['change_type'] == 'updated';
          return changed
              ? (p.getBool('notify_updates') ?? true)
              : (p.getBool('notify_new_results') ?? true);
        }).toList();
        if (allowed.isEmpty) {
          await p.setInt('lastResult', results.first['id'] as int);
          return true;
        }
        await initNotices();
        final latest = allowed.first;
        final changed = latest['change_type'] == 'updated';
        await notices.show(
          id: (latest['id'] as int?) ?? 1,
          title: changed ? 'Friday: natija yangilandi' : 'Friday: yangi natija',
          body: allowed.length == 1
              ? '${latest['query']} bo‘yicha ${changed ? 'o‘zgargan yangi' : 'yangi'} ma’lumot topildi'
              : '${allowed.length} ta task bo‘yicha yangi ma’lumot topildi',
          notificationDetails: const NotificationDetails(
            android: AndroidNotificationDetails(
              'agent_results',
              'Agent natijalari',
              channelDescription: 'Yangi qidiruv natijalari',
              importance: Importance.high,
            ),
          ),
        );
        await p.setInt('lastResult', results.first['id'] as int);
      }
      return true;
    } catch (_) {
      return false;
    }
  });
}
