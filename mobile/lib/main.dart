import 'dart:convert';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:workmanager/workmanager.dart';

const defaultServer = String.fromEnvironment('SERVER_URL', defaultValue: 'http://10.0.2.2:8080');
final notices = FlutterLocalNotificationsPlugin();
Future<void> initNotices() async => notices.initialize(settings: const InitializationSettings(android: AndroidInitializationSettings('@mipmap/ic_launcher')));

@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, inputData) async {
    try {
      final p = await SharedPreferences.getInstance();
      if (p.getString('token') == null) return true;
      final response = await http.get(Uri.parse('${p.getString('server') ?? defaultServer}/results'), headers: {'Authorization': 'Bearer ${p.getString('token')}'}).timeout(const Duration(seconds: 20));
      if (response.statusCode != 200) return false;
      final results = jsonDecode(response.body) as List;
      final fresh = results.where((r) => (r['id'] as int) > (p.getInt('lastResult') ?? 0)).toList();
      if (fresh.isNotEmpty) {
        await initNotices();
        await notices.show(id: 1, title: 'Yangi natijalar topildi', body: '${fresh.length} ta yangi natijani ko‘rish uchun ilovani oching', notificationDetails: const NotificationDetails(android: AndroidNotificationDetails('agent_results', 'Agent natijalari', channelDescription: 'Yangi qidiruv natijalari', importance: Importance.high)));
        await p.setInt('lastResult', results.first['id'] as int);
      }
      return true;
    } catch (_) { return false; }
  });
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final p = await SharedPreferences.getInstance();
  if (p.getString('token') == null) {
    final random = Random.secure();
    await p.setString('token', List.generate(32, (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0')).join());
  }
  await initNotices();
  await notices.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()?.requestNotificationsPermission();
  await Workmanager().initialize(callbackDispatcher);
  await Workmanager().registerPeriodicTask('agent-check', 'check-results', frequency: const Duration(minutes: 15), constraints: Constraints(networkType: NetworkType.connected));
  runApp(const AgentApp());
}

class AgentApp extends StatelessWidget {
  const AgentApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(title: 'Shaxsiy agent', debugShowCheckedModeBanner: false, theme: ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff4055c8)), useMaterial3: true), home: const Home());
}

class Home extends StatefulWidget {
  const Home({super.key});
  @override State<Home> createState() => _HomeState();
}
class _HomeState extends State<Home> {
  List<dynamic> tasks = [], results = [];
  bool loading = false;
  String? error;
  int tab = 0;
  @override void initState() { super.initState(); refresh(); }
  Future<http.Response> request(String path, {Map<String, dynamic>? body}) async {
    final p = await SharedPreferences.getInstance();
    final uri = Uri.parse('${p.getString('server') ?? defaultServer}$path');
    final headers = {'Authorization': 'Bearer ${p.getString('token')}', 'Content-Type': 'application/json'};
    final response = body == null ? await http.get(uri, headers: headers).timeout(const Duration(seconds: 20)) : await http.post(uri, headers: headers, body: jsonEncode(body)).timeout(const Duration(seconds: 20));
    if (response.statusCode >= 400) throw Exception(jsonDecode(response.body)['error'] ?? 'Server xatosi');
    return response;
  }
  Future<void> refresh() async {
    setState(() { loading = true; error = null; });
    try {
      final responses = await Future.wait([request('/tasks'), request('/results')]);
      if (!mounted) return;
      setState(() { tasks = jsonDecode(responses[0].body); results = jsonDecode(responses[1].body); });
      if (results.isNotEmpty) { final p = await SharedPreferences.getInstance(); await p.setInt('lastResult', results.first['id'] as int); }
    } catch (e) { if (mounted) setState(() => error = 'Serverga ulanib bo‘lmadi. Server manzilini tekshiring. $e'); }
    finally { if (mounted) setState(() => loading = false); }
  }
  Future<void> action(String path, Map<String, dynamic> body) async {
    try { await request(path, body: body); await refresh(); }
    catch (e) { if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$e'))); }
  }
  Future<void> configure() async {
    final p = await SharedPreferences.getInstance();
    final c = TextEditingController(text: p.getString('server') ?? defaultServer);
    if (!mounted) return;
    final value = await showDialog<String>(context: context, builder: (context) => AlertDialog(title: const Text('Server manzili'), content: TextField(controller: c, decoration: const InputDecoration(hintText: 'http://192.168.1.10:8080', helperText: 'Telefon server bilan bir tarmoqda bo‘lsin')), actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Bekor qilish')), FilledButton(onPressed: () => Navigator.pop(context, c.text.trim()), child: const Text('Saqlash'))]));
    if (value != null) {
      final uri = Uri.tryParse(value);
      if (uri == null || !['http', 'https'].contains(uri.scheme) || uri.host.isEmpty || uri.path != '' || uri.hasQuery || uri.hasFragment) {
        if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('To‘g‘ri server manzilini kiriting')));
        return;
      }
      await p.setString('server', value);
      await refresh();
    }
  }
  Future<void> createTask() async {
    final c = TextEditingController();
    int interval = 24;
    final data = await showDialog<Map<String, dynamic>>(context: context, builder: (context) => StatefulBuilder(builder: (context, change) => AlertDialog(title: const Text('Yangi topshiriq'), content: Column(mainAxisSize: MainAxisSize.min, children: [TextField(controller: c, maxLines: 4, maxLength: 2000, decoration: const InputDecoration(hintText: 'Masalan: Markaziy Osiyodagi fizika konferensiyalarini qidir', border: OutlineInputBorder())), const SizedBox(height: 12), DropdownButtonFormField<int>(initialValue: interval, decoration: const InputDecoration(labelText: 'Qanchalik tez-tez?'), items: const [DropdownMenuItem(value: 12, child: Text('Har 12 soatda')), DropdownMenuItem(value: 24, child: Text('Har 24 soatda'))], onChanged: (v) => change(() => interval = v!))]), actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Bekor qilish')), FilledButton(onPressed: () { if (c.text.trim().length >= 3) Navigator.pop(context, {'query': c.text.trim(), 'interval_hours': interval}); }, child: const Text('Yaratish'))])));
    if (data != null) await action('/tasks', data);
  }
  @override Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Shaxsiy agent'), actions: [IconButton(onPressed: refresh, icon: const Icon(Icons.refresh), tooltip: 'Yangilash'), IconButton(onPressed: configure, icon: const Icon(Icons.settings_outlined), tooltip: 'Server')]),
    body: RefreshIndicator(onRefresh: refresh, child: ListView(padding: const EdgeInsets.all(16), children: [
      if (error != null) Card(color: Theme.of(context).colorScheme.errorContainer, child: Padding(padding: const EdgeInsets.all(16), child: Text(error!))),
      if (loading) const LinearProgressIndicator(),
      if (tab == 0 && tasks.isEmpty && !loading) const Padding(padding: EdgeInsets.all(24), child: Text('Hali topshiriq yo‘q. Agentga nima izlash kerakligini ayting.')),
      if (tab == 1 && results.isEmpty && !loading) const Padding(padding: EdgeInsets.all(24), child: Text('Hali natija yo‘q. Birinchi qidiruv biroz vaqt olishi mumkin.')),
      if (tab == 0) ...tasks.map((t) => Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(t['query'], style: Theme.of(context).textTheme.titleMedium), const SizedBox(height: 8), Text('${t['active'] == 1 ? 'Faol' : 'To‘xtatilgan'} · Har ${t['interval_hours']} soatda'), if (t['error'] != null) Text('Xato: ${t['error']}', style: TextStyle(color: Theme.of(context).colorScheme.error)), Wrap(spacing: 8, children: [TextButton(onPressed: () => action('/tasks/${t['id']}/${t['active'] == 1 ? 'pause' : 'resume'}', {}), child: Text(t['active'] == 1 ? 'To‘xtatish' : 'Davom ettirish')), if (t['active'] == 1) TextButton(onPressed: () => action('/tasks/${t['id']}/run', {}), child: const Text('Hozir qidirish'))])])))),
      if (tab == 1) ...results.map((r) => Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(r['query'], style: Theme.of(context).textTheme.titleMedium), const SizedBox(height: 8), Text(r['summary']), const SizedBox(height: 8), ...(r['sources'] as List).map((s) => TextButton.icon(onPressed: () => launchUrl(Uri.parse(s['url']), mode: LaunchMode.externalApplication), icon: const Icon(Icons.open_in_new, size: 16), label: Text(s['title'], maxLines: 2, overflow: TextOverflow.ellipsis)))])))),
    ])),
    floatingActionButton: FloatingActionButton.extended(onPressed: createTask, icon: const Icon(Icons.add), label: const Text('Topshiriq')),
    bottomNavigationBar: NavigationBar(selectedIndex: tab, onDestinationSelected: (v) => setState(() => tab = v), destinations: const [NavigationDestination(icon: Icon(Icons.auto_awesome_outlined), label: 'Topshiriqlar'), NavigationDestination(icon: Icon(Icons.inbox_outlined), label: 'Natijalar')]),
  );
}
