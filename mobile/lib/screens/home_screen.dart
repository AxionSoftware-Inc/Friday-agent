import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../config.dart';
import '../services/api_client.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});
  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  static const ink = Color(0xff172033);
  static const muted = Color(0xff738096);
  static const violet = Color(0xff6758e8);
  static const mint = Color(0xff22b892);
  static const canvas = Color(0xfff7f8fc);

  List<dynamic> tasks = [];
  List<dynamic> results = [];
  List<dynamic> capabilities = [
    {'name': 'web_search', 'label': 'Internet qidiruv'},
    {'name': 'price_monitor', 'label': 'Narx kuzatuvi'},
    {'name': 'digest', 'label': 'Qisqa xulosa'},
  ];
  bool loading = false;
  String? error;
  int tab = 0;

  @override
  void initState() {
    super.initState();
    refresh();
  }

  String _time(dynamic unixSeconds) {
    if (unixSeconds == null) return '';
    final dt = DateTime.fromMillisecondsSinceEpoch(
      ((unixSeconds as num) * 1000).round(),
    ).toLocal();
    return '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
  }

  String _date(dynamic unixSeconds) {
    if (unixSeconds == null) return '';
    final dt = DateTime.fromMillisecondsSinceEpoch(
      ((unixSeconds as num) * 1000).round(),
    ).toLocal();
    return '${dt.day.toString().padLeft(2, '0')}.${dt.month.toString().padLeft(2, '0')}';
  }

  String _capLabel(String? name) {
    for (final c in capabilities) {
      if (c['name'] == name) return c['label'] as String;
    }
    return 'Internet qidiruv';
  }

  Future<void> refresh() async {
    if (mounted)
      setState(() {
        loading = true;
        error = null;
      });
    try {
      final fetched = await Future.wait([
        ApiClient.getTasks(),
        ApiClient.getResults(),
        ApiClient.getCapabilities().catchError((_) => capabilities),
      ]);
      if (!mounted) return;
      setState(() {
        tasks = fetched[0];
        results = fetched[1];
        capabilities = fetched[2];
      });
      if (results.isNotEmpty) {
        final p = await SharedPreferences.getInstance();
        await p.setInt('lastResult', results.first['id'] as int);
      }
    } catch (_) {
      if (mounted)
        setState(
          () => error = 'Serverga ulanib bo‘lmadi. Manzilni tekshiring.',
        );
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> _run(Future<void> Function() fn) async {
    try {
      await fn();
      await refresh();
    } catch (e) {
      if (mounted)
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$e')));
    }
  }

  Future<void> configure() async {
    final p = await SharedPreferences.getInstance();
    final controller = TextEditingController(
      text: p.getString('server') ?? defaultServer,
    );
    if (!mounted) return;
    final value = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Server manzili'),
        content: TextField(
          controller: controller,
          decoration: const InputDecoration(
            hintText: 'http://192.168.1.10:8080',
            helperText: 'Telefon server bilan bir tarmoqda bo‘lsin',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('Saqlash'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (value == null) return;
    final uri = Uri.tryParse(value);
    if (uri == null ||
        !['http', 'https'].contains(uri.scheme) ||
        uri.host.isEmpty ||
        uri.path != '' ||
        uri.hasQuery ||
        uri.hasFragment) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('To‘g‘ri server manzilini kiriting')),
        );
      return;
    }
    await p.setString('server', value);
    await refresh();
  }

  Future<void> createTask({String? preset, String? presetCapability}) async {
    final controller = TextEditingController(text: preset ?? '');
    int interval = 24;
    String capability =
        presetCapability ??
        (capabilities.isNotEmpty
            ? capabilities.first['name'] as String
            : 'web_search');
    final data = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (context) => StatefulBuilder(
        builder: (context, change) => Container(
          padding: EdgeInsets.fromLTRB(
            20,
            12,
            20,
            MediaQuery.of(context).viewInsets.bottom + 20,
          ),
          decoration: const BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 42,
                  height: 4,
                  decoration: BoxDecoration(
                    color: const Color(0xffd9dce6),
                    borderRadius: BorderRadius.circular(4),
                  ),
                ),
              ),
              const SizedBox(height: 18),
              const Text(
                'Yangi monitoring',
                style: TextStyle(
                  fontSize: 21,
                  fontWeight: FontWeight.w700,
                  color: ink,
                ),
              ),
              const SizedBox(height: 6),
              const Text(
                'Friday siz uchun muntazam qidiradi va kerakli natija chiqsa xabar beradi.',
                style: TextStyle(color: muted, height: 1.35),
              ),
              const SizedBox(height: 18),
              TextField(
                controller: controller,
                autofocus: preset == null,
                maxLines: 3,
                maxLength: 2000,
                decoration: InputDecoration(
                  hintText: 'Masalan: Toshkentdagi AI konferensiyalarini qidir',
                  filled: true,
                  fillColor: canvas,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(16),
                    borderSide: BorderSide.none,
                  ),
                ),
              ),
              const SizedBox(height: 6),
              DropdownButtonFormField<String>(
                initialValue: capabilities.any((c) => c['name'] == capability)
                    ? capability
                    : null,
                decoration: const InputDecoration(
                  labelText: 'Qidiruv turi',
                  prefixIcon: Icon(Icons.tune_rounded, color: violet),
                ),
                items: capabilities
                    .map(
                      (cap) => DropdownMenuItem<String>(
                        value: cap['name'] as String,
                        child: Text(cap['label'] as String),
                      ),
                    )
                    .toList(),
                onChanged: (value) {
                  if (value != null) change(() => capability = value);
                },
              ),
              const SizedBox(height: 14),
              Row(
                children: [
                  Expanded(
                    child: SegmentedButton<int>(
                      segments: const [
                        ButtonSegment(value: 12, label: Text('12 soat')),
                        ButtonSegment(value: 24, label: Text('24 soat')),
                      ],
                      selected: {interval},
                      onSelectionChanged: (v) =>
                          change(() => interval = v.first),
                    ),
                  ),
                  const SizedBox(width: 10),
                  FilledButton(
                    style: FilledButton.styleFrom(
                      backgroundColor: violet,
                      padding: const EdgeInsets.symmetric(
                        horizontal: 18,
                        vertical: 15,
                      ),
                    ),
                    onPressed: () {
                      if (controller.text.trim().length >= 3)
                        Navigator.pop(context, {
                          'query': controller.text.trim(),
                          'capability': capability,
                          'interval_hours': interval,
                        });
                    },
                    child: const Text('Boshlash'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
    controller.dispose();
    if (data != null)
      await _run(
        () => ApiClient.createTask(
          data['query'] as String,
          data['interval_hours'] as int,
          capability: data['capability'] as String,
        ),
      );
  }

  Future<void> _deleteTask(int id) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Monitoringni o‘chirish?'),
        content: const Text('Uning saqlangan natijalari ham o‘chiriladi.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Bekor'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('O‘chirish'),
          ),
        ],
      ),
    );
    if (yes == true) await _run(() => ApiClient.deleteTask(id));
  }

  Future<void> _openUrl(String url) async {
    try {
      if (!await launchUrl(
        Uri.parse(url),
        mode: LaunchMode.externalApplication,
      ))
        throw Exception();
    } catch (_) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Havolani ochib bo‘lmadi')),
        );
    }
  }

  Widget _avatar({bool small = false}) => Container(
    width: small ? 30 : 42,
    height: small ? 30 : 42,
    decoration: BoxDecoration(
      gradient: const LinearGradient(
        colors: [Color(0xff7566f5), Color(0xff4b9df8)],
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
      ),
      borderRadius: BorderRadius.circular(small ? 10 : 14),
      boxShadow: [
        BoxShadow(
          color: violet.withValues(alpha: .22),
          blurRadius: 10,
          offset: const Offset(0, 4),
        ),
      ],
    ),
    child: Icon(
      Icons.auto_awesome_rounded,
      color: Colors.white,
      size: small ? 16 : 22,
    ),
  );
  Widget _circleButton(IconData icon, VoidCallback onTap) => Material(
    color: Colors.white,
    borderRadius: BorderRadius.circular(13),
    child: InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(13),
      child: SizedBox(
        width: 38,
        height: 38,
        child: Icon(icon, color: muted, size: 19),
      ),
    ),
  );
  Widget _header() => Padding(
    padding: const EdgeInsets.fromLTRB(20, 16, 20, 12),
    child: Row(
      children: [
        _avatar(),
        const SizedBox(width: 12),
        const Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Friday',
                style: TextStyle(
                  fontSize: 21,
                  fontWeight: FontWeight.w800,
                  color: ink,
                  letterSpacing: -.4,
                ),
              ),
              SizedBox(height: 2),
              Text(
                'Shaxsiy AI agent',
                style: TextStyle(fontSize: 12, color: muted),
              ),
            ],
          ),
        ),
        _circleButton(Icons.tune_rounded, configure),
        const SizedBox(width: 6),
        _circleButton(Icons.refresh_rounded, refresh),
      ],
    ),
  );
  Widget _statusPill() => Container(
    padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
    decoration: BoxDecoration(
      color: const Color(0xffe9faf5),
      borderRadius: BorderRadius.circular(20),
    ),
    child: const Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(Icons.circle, size: 7, color: mint),
        SizedBox(width: 6),
        Text(
          'Agent faol',
          style: TextStyle(
            fontSize: 12,
            color: Color(0xff198b71),
            fontWeight: FontWeight.w700,
          ),
        ),
      ],
    ),
  );

  Widget _hero() => Container(
    margin: const EdgeInsets.fromLTRB(20, 4, 20, 18),
    padding: const EdgeInsets.all(20),
    decoration: BoxDecoration(
      gradient: const LinearGradient(
        colors: [Color(0xff27214d), Color(0xff40318a)],
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
      ),
      borderRadius: BorderRadius.circular(24),
      boxShadow: [
        BoxShadow(
          color: const Color(0xff3c2b8c).withValues(alpha: .18),
          blurRadius: 20,
          offset: const Offset(0, 10),
        ),
      ],
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            const Expanded(
              child: Text(
                'Bugun nima\nkuzatamiz?',
                style: TextStyle(
                  color: Colors.white,
                  fontSize: 24,
                  height: 1.12,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -.5,
                ),
              ),
            ),
            _statusPill(),
          ],
        ),
        const SizedBox(height: 14),
        Text(
          tasks.isEmpty
              ? 'Bir marta ayting — Friday qolganini o‘zi qiladi.'
              : '${tasks.where((t) => t['active'] == 1).length} ta faol monitoring siz uchun ishlayapti.',
          style: TextStyle(
            color: Colors.white.withValues(alpha: .72),
            fontSize: 13,
            height: 1.35,
          ),
        ),
        const SizedBox(height: 18),
        GestureDetector(
          onTap: () => createTask(),
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: .13),
              borderRadius: BorderRadius.circular(15),
              border: Border.all(color: Colors.white.withValues(alpha: .18)),
            ),
            child: const Row(
              children: [
                Icon(Icons.add_rounded, color: Colors.white, size: 20),
                SizedBox(width: 8),
                Text(
                  'Yangi topshiriq yozish',
                  style: TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                    fontSize: 13,
                  ),
                ),
                Spacer(),
                Icon(
                  Icons.arrow_forward_rounded,
                  color: Colors.white70,
                  size: 18,
                ),
              ],
            ),
          ),
        ),
      ],
    ),
  );

  Widget _quickStart() => Padding(
    padding: const EdgeInsets.fromLTRB(20, 0, 20, 18),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Tez boshlash',
          style: TextStyle(
            fontWeight: FontWeight.w800,
            color: ink,
            fontSize: 16,
          ),
        ),
        const SizedBox(height: 10),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(
            children: [
              _quickChip(
                Icons.work_outline_rounded,
                'Ish qidirish',
                'Tajriba va ko‘nikmalarimga mos yangi ishlarni qidir',
                'job_search',
              ),
              _quickChip(
                Icons.shopping_bag_outlined,
                'OLX / do‘kon',
                'OLX va do‘konlardan kerakli mahsulotni top',
                'market_search',
              ),
              _quickChip(
                Icons.notifications_none_rounded,
                'Yangiliklar',
                'Menga kerakli mavzudagi eng yangi xabarlarni qidir',
                'news_watch',
              ),
            ],
          ),
        ),
      ],
    ),
  );
  Widget _quickChip(
    IconData icon,
    String label,
    String prompt,
    String capability,
  ) => GestureDetector(
    onTap: () => createTask(preset: prompt, presetCapability: capability),
    child: Container(
      margin: const EdgeInsets.only(right: 9),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: const Color(0xffe7e9f1)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 17, color: violet),
          const SizedBox(width: 7),
          Text(
            label,
            style: const TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: ink,
            ),
          ),
        ],
      ),
    ),
  );

  Widget _taskCard(dynamic t) {
    final active = t['active'] == 1;
    return Container(
      margin: const EdgeInsets.fromLTRB(20, 0, 20, 11),
      padding: const EdgeInsets.all(15),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: const Color(0xffe9ebf2)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: .025),
            blurRadius: 12,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 36,
                height: 36,
                decoration: BoxDecoration(
                  color: active
                      ? const Color(0xffeeeaff)
                      : const Color(0xfff0f1f5),
                  borderRadius: BorderRadius.circular(11),
                ),
                child: Icon(
                  active ? Icons.radar_rounded : Icons.pause_rounded,
                  color: active ? violet : muted,
                  size: 19,
                ),
              ),
              const SizedBox(width: 11),
              Expanded(
                child: Text(
                  t['query'],
                  maxLines: 3,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 14,
                    height: 1.35,
                    fontWeight: FontWeight.w700,
                    color: ink,
                  ),
                ),
              ),
              PopupMenuButton<String>(
                padding: EdgeInsets.zero,
                icon: const Icon(Icons.more_horiz_rounded, color: muted),
                onSelected: (v) {
                  if (v == 'delete') _deleteTask(t['id'] as int);
                  if (v == 'run')
                    _run(() => ApiClient.taskAction(t['id'] as int, 'run'));
                  if (v == 'toggle')
                    _run(
                      () => ApiClient.taskAction(
                        t['id'] as int,
                        active ? 'pause' : 'resume',
                      ),
                    );
                },
                itemBuilder: (context) => [
                  PopupMenuItem(
                    value: 'toggle',
                    child: Text(active ? 'To‘xtatish' : 'Davom ettirish'),
                  ),
                  if (active)
                    const PopupMenuItem(
                      value: 'run',
                      child: Text('Hozir qidirish'),
                    ),
                  const PopupMenuItem(
                    value: 'delete',
                    child: Text('O‘chirish'),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              const Icon(Icons.schedule_rounded, size: 15, color: muted),
              const SizedBox(width: 5),
              Text(
                'Har ${t['interval_hours']} soatda',
                style: const TextStyle(fontSize: 12, color: muted),
              ),
              const SizedBox(width: 13),
              const Icon(Icons.auto_awesome_rounded, size: 14, color: violet),
              const SizedBox(width: 5),
              Expanded(
                child: Text(
                  _capLabel(t['capability'] as String?),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 12, color: muted),
                ),
              ),
              if (t['last_run'] != null)
                Text(
                  _time(t['last_run']),
                  style: const TextStyle(fontSize: 11, color: muted),
                ),
            ],
          ),
          if (t['error'] != null)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                '${t['error']}',
                style: const TextStyle(fontSize: 12, color: Color(0xffd44a5a)),
              ),
            ),
        ],
      ),
    );
  }

  Widget _resultCard(dynamic r) {
    final sources = (r['sources'] as List).take(4).toList();
    return Container(
      margin: const EdgeInsets.fromLTRB(20, 0, 20, 14),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _avatar(small: true),
          const SizedBox(width: 10),
          Expanded(
            child: Container(
              padding: const EdgeInsets.all(15),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: const BorderRadius.only(
                  topRight: Radius.circular(18),
                  bottomLeft: Radius.circular(18),
                  bottomRight: Radius.circular(18),
                ),
                border: Border.all(color: const Color(0xffe8eaf2)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Friday topdi',
                          style: TextStyle(
                            color: ink,
                            fontSize: 13,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                      Text(
                        '${_date(r['created'])}  ${_time(r['created'])}',
                        style: const TextStyle(color: muted, fontSize: 10),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    r['summary'],
                    style: const TextStyle(
                      color: ink,
                      fontSize: 13.5,
                      height: 1.45,
                    ),
                  ),
                  if (sources.isNotEmpty) ...[
                    const SizedBox(height: 11),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: sources
                          .map(
                            (s) => ActionChip(
                              visualDensity: VisualDensity.compact,
                              avatar: const Icon(Icons.link_rounded, size: 14),
                              label: ConstrainedBox(
                                constraints: const BoxConstraints(
                                  maxWidth: 150,
                                ),
                                child: Text(
                                  s['title'],
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(fontSize: 11),
                                ),
                              ),
                              onPressed: () => _openUrl(s['url'] as String),
                            ),
                          )
                          .toList(),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _emptyResults() => Padding(
    padding: const EdgeInsets.fromLTRB(28, 70, 28, 20),
    child: Column(
      children: [
        Container(
          width: 64,
          height: 64,
          decoration: BoxDecoration(
            color: const Color(0xffeeeaff),
            borderRadius: BorderRadius.circular(21),
          ),
          child: const Icon(Icons.inbox_rounded, color: violet, size: 30),
        ),
        const SizedBox(height: 16),
        const Text(
          'Hali natija yo‘q',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w800,
            color: ink,
          ),
        ),
        const SizedBox(height: 7),
        const Text(
          'Friday yangi ma’lumot topishi bilan shu yerda xabar beradi.',
          textAlign: TextAlign.center,
          style: TextStyle(color: muted, height: 1.4, fontSize: 13),
        ),
      ],
    ),
  );

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: canvas,
    body: SafeArea(
      child: Column(
        children: [
          _header(),
          if (loading)
            const LinearProgressIndicator(
              minHeight: 2,
              color: violet,
              backgroundColor: Colors.transparent,
            ),
          Expanded(
            child: RefreshIndicator(
              color: violet,
              onRefresh: refresh,
              child: ListView(
                padding: const EdgeInsets.only(top: 4, bottom: 120),
                children: [
                  if (error != null)
                    Container(
                      margin: const EdgeInsets.fromLTRB(20, 5, 20, 12),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: const Color(0xffffe9ed),
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Text(
                        error!,
                        style: const TextStyle(
                          color: Color(0xffb63c4d),
                          fontSize: 12,
                        ),
                      ),
                    ),
                  if (tab == 0) ...[
                    _hero(),
                    if (tasks.isEmpty && !loading) _quickStart(),
                    if (tasks.isNotEmpty) ...[
                      const Padding(
                        padding: EdgeInsets.fromLTRB(20, 0, 20, 11),
                        child: Text(
                          'Aktiv tasklar',
                          style: TextStyle(
                            fontWeight: FontWeight.w800,
                            color: ink,
                            fontSize: 16,
                          ),
                        ),
                      ),
                      ...tasks.map(_taskCard),
                    ],
                  ] else ...[
                    const Padding(
                      padding: EdgeInsets.fromLTRB(20, 12, 20, 15),
                      child: Text(
                        'Agent xabarlari',
                        style: TextStyle(
                          fontWeight: FontWeight.w800,
                          color: ink,
                          fontSize: 22,
                          letterSpacing: -.4,
                        ),
                      ),
                    ),
                    if (results.isEmpty && !loading) _emptyResults(),
                    ...results.map(_resultCard),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    ),
    floatingActionButton: tab == 0
        ? FloatingActionButton.extended(
            backgroundColor: violet,
            foregroundColor: Colors.white,
            elevation: 5,
            onPressed: () => createTask(),
            icon: const Icon(Icons.add_rounded),
            label: const Text(
              'Yangi task',
              style: TextStyle(fontWeight: FontWeight.w700),
            ),
          )
        : null,
    floatingActionButtonLocation: FloatingActionButtonLocation.centerFloat,
    bottomNavigationBar: NavigationBar(
      height: 72,
      backgroundColor: Colors.white,
      indicatorColor: const Color(0xffeeeaff),
      selectedIndex: tab,
      onDestinationSelected: (v) => setState(() => tab = v),
      destinations: const [
        NavigationDestination(
          icon: Icon(Icons.radar_outlined),
          selectedIcon: Icon(Icons.radar_rounded, color: violet),
          label: 'Aktiv tasklar',
        ),
        NavigationDestination(
          icon: Icon(Icons.forum_outlined),
          selectedIcon: Icon(Icons.forum_rounded, color: violet),
          label: 'Bildirishnomalar',
        ),
      ],
    ),
  );
}
