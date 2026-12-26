import 'package:flutter_local_notifications/flutter_local_notifications.dart';

const defaultServer = String.fromEnvironment(
  'SERVER_URL',
  defaultValue: 'http://10.0.2.2:8080',
);

final notices = FlutterLocalNotificationsPlugin();

Future<void> initNotices() async {
  await notices.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@drawable/ic_launcher'),
    ),
  );
}
