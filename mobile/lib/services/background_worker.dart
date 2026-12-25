import 'dart:convert';

import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import '../config.dart';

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
        await initNotices();
        final latest = fresh.first;
        final changed = latest['change_type'] == 'updated';
        await notices.show(
          id: (latest['id'] as int?) ?? 1,
          title: changed ? 'Friday: natija yangilandi' : 'Friday: yangi natija',
          body: fresh.length == 1
              ? '${latest['query']} bo‘yicha ${changed ? 'o‘zgargan yangi' : 'yangi'} ma’lumot topildi'
              : '${fresh.length} ta task bo‘yicha yangi ma’lumot topildi',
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
