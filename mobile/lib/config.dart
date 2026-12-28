import 'package:flutter_local_notifications/flutter_local_notifications.dart';

const defaultServer = String.fromEnvironment(
  'SERVER_URL',
  // Physical phones/tablets on the local network must use the host's LAN
  // address. `10.0.2.2` only works from an Android emulator.
  defaultValue: 'http://192.168.8.101:8080',
);

final notices = FlutterLocalNotificationsPlugin();

Future<void> initNotices() async {
  await notices.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@drawable/ic_launcher'),
    ),
  );
}
