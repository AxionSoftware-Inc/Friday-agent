import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../config.dart';
import '../services/api_client.dart';

class _ChatMessage {
  _ChatMessage({
    required this.user,
    required this.text,
    this.sources = const [],
  });
  final bool user;
  final String text;
  final List<dynamic> sources;

  Map<String, dynamic> toJson() => {
    'user': user,
    'text': text,
    'sources': sources,
  };

  factory _ChatMessage.fromJson(Map<String, dynamic> json) => _ChatMessage(
    user: json['user'] == true,
    text: '${json['text'] ?? ''}',
    sources: (json['sources'] as List?)?.toList() ?? const [],
  );
}

class _ChatSession {
  _ChatSession({
    required this.id,
    required this.title,
    List<_ChatMessage>? messages,
  }) : messages = messages ?? <_ChatMessage>[];
  final String id;
  String title;
  List<_ChatMessage> messages;

  Map<String, dynamic> toJson() => {
    'id': id,
    'title': title,
    'messages': messages.map((message) => message.toJson()).toList(),
  };

  factory _ChatSession.fromJson(Map<String, dynamic> json) => _ChatSession(
    id: '${json['id'] ?? DateTime.now().microsecondsSinceEpoch}',
    title: '${json['title'] ?? 'Yangi chat'}',
    messages: ((json['messages'] as List?) ?? const [])
        .whereType<Map>()
        .map(
          (message) =>
              _ChatMessage.fromJson(Map<String, dynamic>.from(message)),
        )
        .toList(),
  );
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});
  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  static const ink = Color(0xff172033);
  static const muted = Color(0xff738096);
  static const violet = Color(0xff6758e8);
  static const canvas = Color(0xfff7f8fc);

  final composer = TextEditingController();
  List<_ChatSession> chats = [];
  List<dynamic> tasks = [];
  List<dynamic> memory = [];
  Map<String, dynamic> usage = {};
  int selectedChat = 0;
  bool loading = true;
  bool sending = false;
  String? error;

  _ChatSession get current => chats[selectedChat];

  @override
  void initState() {
    super.initState();
    _bootstrap();
  }

  @override
  void dispose() {
    composer.dispose();
    super.dispose();
  }

  Future<void> _bootstrap() async {
    await _loadChats();
    await refresh();
  }

  Future<void> _loadChats() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('chat_history');
    if (raw != null) {
      try {
        chats = (jsonDecode(raw) as List)
            .whereType<Map>()
            .map(
              (item) => _ChatSession.fromJson(Map<String, dynamic>.from(item)),
            )
            .toList();
      } catch (_) {
        chats = [];
      }
    }
    if (chats.isEmpty) {
      chats = [
        _ChatSession(
          id: DateTime.now().microsecondsSinceEpoch.toString(),
          title: 'Yangi chat',
        ),
      ];
    }
    if (mounted) setState(() {});
  }

  Future<void> _saveChats() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(
      'chat_history',
      jsonEncode(chats.map((chat) => chat.toJson()).toList()),
    );
  }

  Future<void> refresh() async {
    if (mounted) setState(() => error = null);
    try {
      final data = await Future.wait([
        ApiClient.getTasks(),
        ApiClient.getMemory().catchError((_) => <dynamic>[]),
        ApiClient.getUsage().catchError((_) => <String, dynamic>{}),
      ]);
      if (!mounted) return;
      setState(() {
        tasks = data[0] as List<dynamic>;
        memory = data[1] as List<dynamic>;
        usage = data[2] as Map<String, dynamic>;
        loading = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        loading = false;
        error = 'Serverga ulanib bo‘lmadi. Sozlamalardan manzilni tekshiring.';
      });
    }
  }

  void _newChat() {
    setState(() {
      chats.insert(
        0,
        _ChatSession(
          id: DateTime.now().microsecondsSinceEpoch.toString(),
          title: 'Yangi chat',
        ),
      );
      selectedChat = 0;
    });
    _saveChats();
    if (MediaQuery.sizeOf(context).width < 900) Navigator.of(context).pop();
  }

  void _selectChat(int index) {
    setState(() => selectedChat = index);
    if (MediaQuery.sizeOf(context).width < 900) Navigator.of(context).pop();
  }

  Future<void> _send([String? suggested]) async {
    final text = (suggested ?? composer.text).trim();
    if (text.isEmpty || sending) return;
    composer.clear();
    setState(() {
      current.messages.add(_ChatMessage(user: true, text: text));
      if (current.title == 'Yangi chat')
        current.title = text.length > 36 ? '${text.substring(0, 36)}…' : text;
      sending = true;
    });
    await _saveChats();
    try {
      final answer = await ApiClient.chat(text);
      if (!mounted) return;
      setState(() {
        current.messages.add(
          _ChatMessage(
            user: false,
            text: '${answer['summary'] ?? 'Javob olinmadi'}',
            sources: (answer['sources'] as List?)?.toList() ?? const [],
          ),
        );
        sending = false;
      });
      await _saveChats();
    } catch (_) {
      if (!mounted) return;
      setState(() {
        current.messages.add(
          _ChatMessage(
            user: false,
            text: 'Ulanishda xatolik yuz berdi. Serverni tekshirib, qayta urinib ko‘ring.',
          ),
        );
        sending = false;
      });
      await _saveChats();
    }
  }

  Future<void> configure() async {
    final prefs = await SharedPreferences.getInstance();
    final controller = TextEditingController(
      text: prefs.getString('server') ?? defaultServer,
    );
    if (!mounted) return;
    final value = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Server manzili'),
        content: TextField(
          controller: controller,
          keyboardType: TextInputType.url,
          decoration: const InputDecoration(
            hintText: 'http://192.168.1.10:8080',
            helperText: 'Qurilma server bilan bir Wi‑Fi tarmog‘ida bo‘lsin',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            onPressed: () =>
                Navigator.pop(dialogContext, controller.text.trim()),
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
        uri.host.isEmpty) {
      if (mounted)
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('To‘g‘ri server manzilini kiriting')),
        );
      return;
    }
    await prefs.setString('server', value);
    await refresh();
  }

  Future<void> _addMemory() async {
    final key = TextEditingController();
    final value = TextEditingController();
    final result = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Xotiraga qo‘shish'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: key,
              decoration: const InputDecoration(labelText: 'Nomi'),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: value,
              decoration: const InputDecoration(labelText: 'Qiymati'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Bekor'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(
              dialogContext,
              key.text.trim().isNotEmpty && value.text.trim().isNotEmpty,
            ),
            child: const Text('Saqlash'),
          ),
        ],
      ),
    );
    if (result == true) {
      await ApiClient.saveMemory(key.text.trim(), value.text.trim());
      await refresh();
    }
    key.dispose();
    value.dispose();
  }

  Future<void> _showMemoryPanel() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: SizedBox(
          height: MediaQuery.sizeOf(sheetContext).height * .72,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Padding(
                padding: EdgeInsets.fromLTRB(22, 8, 22, 4),
                child: Text(
                  'Xotira',
                  style: TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                    color: ink,
                  ),
                ),
              ),
              const Padding(
                padding: EdgeInsets.fromLTRB(22, 0, 22, 16),
                child: Text(
                  'Friday siz aytgan doimiy ma’lumotlarni shu yerda saqlaydi.',
                  style: TextStyle(color: muted),
                ),
              ),
              Expanded(
                child: memory.isEmpty
                    ? const Center(
                        child: Text(
                          'Xotira hozircha bo‘sh',
                          style: TextStyle(color: muted),
                        ),
                      )
                    : ListView.separated(
                        padding: const EdgeInsets.symmetric(horizontal: 18),
                        itemCount: memory.length,
                        separatorBuilder: (_, __) => const SizedBox(height: 8),
                        itemBuilder: (_, index) {
                          final item = memory[index];
                          return ListTile(
                            tileColor: canvas,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(14),
                            ),
                            title: Text(
                              '${item['key']}',
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            subtitle: Text('${item['value']}'),
                            trailing: IconButton(
                              icon: const Icon(
                                Icons.delete_outline_rounded,
                                color: muted,
                              ),
                              onPressed: () async {
                                await ApiClient.deleteMemory(item['id'] as int);
                                await refresh();
                                if (mounted) setState(() {});
                              },
                            ),
                          );
                        },
                      ),
              ),
              Padding(
                padding: const EdgeInsets.all(18),
                child: SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _addMemory,
                    icon: const Icon(Icons.add_rounded),
                    label: const Text('Xotira qo‘shish'),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _deleteTask(int id) async {
    await ApiClient.deleteTask(id);
    await refresh();
  }

  Future<void> _createTask() async {
    final controller = TextEditingController();
    var interval = 24;
    final data = await showModalBottomSheet<Map<String, dynamic>>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (context, change) => Padding(
          padding: EdgeInsets.fromLTRB(
            20,
            8,
            20,
            MediaQuery.viewInsetsOf(context).bottom + 20,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Yangi monitoring',
                style: TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w800,
                  color: ink,
                ),
              ),
              const SizedBox(height: 6),
              const Text(
                'Friday bu so‘rovni belgilangan vaqtda qayta bajaradi.',
                style: TextStyle(color: muted),
              ),
              const SizedBox(height: 16),
              TextField(
                controller: controller,
                autofocus: true,
                maxLines: 3,
                decoration: InputDecoration(
                  hintText: 'Masalan: Toshkentdagi yangi Python ishlarini top',
                  filled: true,
                  fillColor: canvas,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(15),
                    borderSide: BorderSide.none,
                  ),
                ),
                onChanged: (_) => change(() {}),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: SegmentedButton<int>(
                      segments: const [
                        ButtonSegment(value: 12, label: Text('12 soat')),
                        ButtonSegment(value: 24, label: Text('24 soat')),
                      ],
                      selected: {interval},
                      onSelectionChanged: (value) =>
                          change(() => interval = value.first),
                    ),
                  ),
                  const SizedBox(width: 10),
                  FilledButton(
                    onPressed: controller.text.trim().length >= 3
                        ? () => Navigator.pop(sheetContext, {
                            'query': controller.text.trim(),
                            'interval': interval,
                          })
                        : null,
                    child: const Text('Saqlash'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
    controller.dispose();
    if (data == null) return;
    try {
      await ApiClient.createTask(
        data['query'] as String,
        data['interval'] as int,
        capability: 'auto',
      );
      await refresh();
    } catch (error) {
      if (mounted)
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$error')));
    }
  }

  Future<void> _showTasksPanel() async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: SizedBox(
          height: MediaQuery.sizeOf(sheetContext).height * .72,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Padding(
                padding: EdgeInsets.fromLTRB(22, 8, 22, 4),
                child: Text(
                  'Tasklarni kuzatish',
                  style: TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                    color: ink,
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(22, 0, 22, 16),
                child: Text(
                  '${tasks.where((task) => task['active'] == 1).length} ta faol task',
                  style: const TextStyle(color: muted),
                ),
              ),
              Expanded(
                child: tasks.isEmpty
                    ? const Center(
                        child: Text(
                          'Hali task yo‘q',
                          style: TextStyle(color: muted),
                        ),
                      )
                    : ListView.separated(
                        padding: const EdgeInsets.symmetric(horizontal: 18),
                        itemCount: tasks.length,
                        separatorBuilder: (_, __) => const SizedBox(height: 8),
                        itemBuilder: (_, index) {
                          final task = tasks[index];
                          final active = task['active'] == 1;
                          return ListTile(
                            tileColor: canvas,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(14),
                            ),
                            leading: Icon(
                              active
                                  ? Icons.radar_rounded
                                  : Icons.pause_rounded,
                              color: active ? violet : muted,
                            ),
                            title: Text(
                              '${task['query']}',
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                            subtitle: Text(
                              'Har ${task['interval_hours']} soatda · ${task['run_count'] ?? 0} marta ishladi'
                              '${(task['failure_count'] ?? 0) > 0 ? ' · ${task['failure_count']} ta xato' : ''}',
                            ),
                            trailing: IconButton(
                              icon: const Icon(
                                Icons.delete_outline_rounded,
                                color: muted,
                              ),
                              onPressed: () async {
                                await _deleteTask(task['id'] as int);
                                if (mounted) setState(() {});
                              },
                            ),
                          );
                        },
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _showUsagePanel() async {
    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(22, 8, 22, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Token sarfi',
                style: TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.w800,
                  color: ink,
                ),
              ),
              const SizedBox(height: 6),
              const Text(
                'Taxminiy hisob: prompt va javob uzunligiga asoslangan.',
                style: TextStyle(color: muted),
              ),
              const SizedBox(height: 18),
              Row(
                children: [
                  _usageStat('So‘rovlar', '${usage['requests'] ?? 0}'),
                  const SizedBox(width: 10),
                  _usageStat('Jami token', '${usage['total_tokens'] ?? 0}'),
                  const SizedBox(width: 10),
                  _usageStat('Cache hit', '${usage['cache_hits'] ?? 0}'),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _usageStat(String label, String value) => Expanded(
    child: Container(
      padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
      decoration: BoxDecoration(
        color: canvas,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        children: [
          Text(
            value,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: violet,
            ),
          ),
          const SizedBox(height: 3),
          Text(label, style: const TextStyle(fontSize: 11, color: muted)),
        ],
      ),
    ),
  );

  Widget _avatar({bool small = false}) => Container(
    width: small ? 30 : 38,
    height: small ? 30 : 38,
    decoration: BoxDecoration(
      gradient: const LinearGradient(
        colors: [Color(0xff7566f5), Color(0xff4b9df8)],
      ),
      borderRadius: BorderRadius.circular(small ? 10 : 12),
    ),
    child: Icon(
      Icons.auto_awesome_rounded,
      color: Colors.white,
      size: small ? 16 : 20,
    ),
  );

  Widget _chatSidebar() => Container(
    color: Colors.white,
    padding: const EdgeInsets.fromLTRB(14, 18, 14, 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            _avatar(),
            const SizedBox(width: 10),
            const Text(
              'Friday',
              style: TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.w800,
                color: ink,
              ),
            ),
          ],
        ),
        const SizedBox(height: 20),
        SizedBox(
          width: double.infinity,
          child: FilledButton.icon(
            onPressed: _newChat,
            icon: const Icon(Icons.add_rounded, size: 19),
            label: const Text('Yangi chat'),
            style: FilledButton.styleFrom(
              backgroundColor: violet,
              foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(vertical: 13),
            ),
          ),
        ),
        const SizedBox(height: 20),
        const Padding(
          padding: EdgeInsets.symmetric(horizontal: 8),
          child: Text(
            'Chatlar',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w800,
              color: muted,
            ),
          ),
        ),
        const SizedBox(height: 8),
        Expanded(
          child: ListView.separated(
            itemCount: chats.length,
            separatorBuilder: (_, __) => const SizedBox(height: 2),
            itemBuilder: (_, index) => ListTile(
              dense: true,
              selected: index == selectedChat,
              selectedTileColor: const Color(0xffeeeaff),
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
              ),
              leading: Icon(
                Icons.chat_bubble_outline_rounded,
                size: 18,
                color: index == selectedChat ? violet : muted,
              ),
              title: Text(
                chats[index].title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: index == selectedChat
                      ? FontWeight.w700
                      : FontWeight.w500,
                  color: ink,
                ),
              ),
              onTap: () => _selectChat(index),
            ),
          ),
        ),
        const Divider(height: 20),
        ListTile(
          dense: true,
          leading: const Icon(
            Icons.delete_sweep_outlined,
            color: muted,
            size: 19,
          ),
          title: const Text(
            'Chatlarni tozalash',
            style: TextStyle(fontSize: 13, color: muted),
          ),
          onTap: () async {
            setState(() {
              chats = [
                _ChatSession(
                  id: DateTime.now().microsecondsSinceEpoch.toString(),
                  title: 'Yangi chat',
                ),
              ];
              selectedChat = 0;
            });
            await _saveChats();
          },
        ),
      ],
    ),
  );

  Widget _settingsSidebar() => Container(
    color: Colors.white,
    padding: const EdgeInsets.fromLTRB(14, 22, 14, 14),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Padding(
          padding: EdgeInsets.symmetric(horizontal: 8),
          child: Text(
            'Boshqaruv',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w800,
              color: ink,
            ),
          ),
        ),
        const SizedBox(height: 18),
        _menuTile(
          Icons.radar_rounded,
          'Tasklarni kuzatish',
          '${tasks.where((task) => task['active'] == 1).length} ta faol',
          _showTasksPanel,
        ),
        _menuTile(
          Icons.add_task_rounded,
          'Yangi monitoring',
          '12 yoki 24 soatda qayta qidiradi',
          _createTask,
        ),
        _menuTile(
          Icons.psychology_alt_outlined,
          'Xotirani sozlash',
          '${memory.length} ta yozuv',
          _showMemoryPanel,
        ),
        _menuTile(
          Icons.speed_rounded,
          'Token sarfi',
          '${usage['total_tokens'] ?? 0} ta taxminiy token',
          _showUsagePanel,
        ),
        _menuTile(
          Icons.tune_rounded,
          'Sozlamalar',
          'Server va ulanish',
          configure,
        ),
        const Spacer(),
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: canvas,
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Row(
            children: [
              Icon(Icons.circle, color: Color(0xff22b892), size: 9),
              SizedBox(width: 8),
              Text(
                'Agent faol',
                style: TextStyle(
                  color: muted,
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
          ),
        ),
      ],
    ),
  );

  Widget _menuTile(
    IconData icon,
    String title,
    String subtitle,
    VoidCallback onTap,
  ) => ListTile(
    contentPadding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
    leading: Container(
      width: 36,
      height: 36,
      decoration: BoxDecoration(
        color: const Color(0xffeeeaff),
        borderRadius: BorderRadius.circular(11),
      ),
      child: Icon(icon, color: violet, size: 19),
    ),
    title: Text(
      title,
      style: const TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w700,
        color: ink,
      ),
    ),
    subtitle: Text(
      subtitle,
      style: const TextStyle(fontSize: 11, color: muted),
    ),
    onTap: onTap,
  );

  Widget _welcome() => Expanded(
    child: Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(22, 28, 22, 18),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            _avatar(),
            const SizedBox(height: 16),
            const Text(
              'Bugun qanday yordam beray?',
              style: TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
                color: ink,
              ),
            ),
            const SizedBox(height: 7),
            const Text(
              'Savol bering yoki yangi doimiy task haqida ayting.',
              textAlign: TextAlign.center,
              style: TextStyle(color: muted),
            ),
            const SizedBox(height: 24),
            Wrap(
              alignment: WrapAlignment.center,
              spacing: 9,
              runSpacing: 9,
              children: [
                _suggestion(
                  Icons.work_outline_rounded,
                  'Menga mos ishlarni top',
                  'Tajriba va ko‘nikmalarimga mos yangi ishlarni top',
                ),
                _suggestion(
                  Icons.shopping_bag_outlined,
                  'Mahsulot qidir',
                  'OLX va do‘konlardan arzon, yaxshi noutbuk top',
                ),
                _suggestion(
                  Icons.event_outlined,
                  'Konferensiya qidir',
                  'Toshkentdagi yaqin AI konferensiyalarini top',
                ),
              ],
            ),
          ],
        ),
      ),
    ),
  );

  Widget _suggestion(IconData icon, String title, String prompt) => InkWell(
    onTap: () => _send(prompt),
    borderRadius: BorderRadius.circular(15),
    child: Container(
      constraints: const BoxConstraints(maxWidth: 215),
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(15),
        border: Border.all(color: const Color(0xffe5e7ef)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, color: violet, size: 19),
          const SizedBox(width: 8),
          Flexible(
            child: Text(
              title,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: ink,
              ),
            ),
          ),
        ],
      ),
    ),
  );

  Widget _messageBubble(_ChatMessage message) {
    final isUser = message.user;
    return Padding(
      padding: const EdgeInsets.fromLTRB(22, 5, 22, 5),
      child: Row(
        mainAxisAlignment: isUser
            ? MainAxisAlignment.end
            : MainAxisAlignment.start,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (!isUser) ...[_avatar(small: true), const SizedBox(width: 9)],
          Flexible(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 12),
              decoration: BoxDecoration(
                color: isUser ? violet : Colors.white,
                borderRadius: BorderRadius.only(
                  topLeft: const Radius.circular(18),
                  topRight: const Radius.circular(18),
                  bottomLeft: Radius.circular(isUser ? 18 : 4),
                  bottomRight: Radius.circular(isUser ? 4 : 18),
                ),
                border: isUser
                    ? null
                    : Border.all(color: const Color(0xffe8eaf1)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    message.text,
                    style: TextStyle(
                      color: isUser ? Colors.white : ink,
                      height: 1.45,
                      fontSize: 14,
                    ),
                  ),
                  if (!isUser && message.sources.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: message.sources
                          .take(4)
                          .map(
                            (source) => ActionChip(
                              visualDensity: VisualDensity.compact,
                              avatar: const Icon(Icons.link_rounded, size: 14),
                              label: Text(
                                '${source['title'] ?? 'Manba'}',
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(fontSize: 11),
                              ),
                              onPressed: () => _openUrl('${source['url']}'),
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

  Future<void> _openUrl(String url) async {
    final uri = Uri.tryParse(url);
    if (uri != null) await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  Widget _composer() => SafeArea(
    top: false,
    child: Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 14),
      child: Container(
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(22),
          border: Border.all(color: const Color(0xffe1e4ed)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: .035),
              blurRadius: 16,
              offset: const Offset(0, 5),
            ),
          ],
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: TextField(
                controller: composer,
                minLines: 1,
                maxLines: 5,
                textInputAction: TextInputAction.newline,
                decoration: const InputDecoration(
                  hintText: 'Fridayga yozing...',
                  border: InputBorder.none,
                  filled: false,
                  contentPadding: EdgeInsets.fromLTRB(17, 13, 8, 13),
                ),
                onSubmitted: (_) => _send(),
              ),
            ),
            Padding(
              padding: const EdgeInsets.only(right: 6, bottom: 6),
              child: IconButton.filled(
                onPressed: sending ? null : () => _send(),
                icon: sending
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.arrow_upward_rounded, size: 19),
                style: IconButton.styleFrom(
                  backgroundColor: violet,
                  foregroundColor: Colors.white,
                ),
              ),
            ),
          ],
        ),
      ),
    ),
  );

  Widget _chatArea(bool wide) => Column(
    children: [
      Container(
        height: 64,
        padding: const EdgeInsets.symmetric(horizontal: 14),
        decoration: const BoxDecoration(
          color: Colors.white,
          border: Border(bottom: BorderSide(color: Color(0xffe9ebf2))),
        ),
        child: Row(
          children: [
            if (!wide)
              Builder(
                builder: (inner) => IconButton(
                  icon: const Icon(Icons.menu_rounded, color: muted),
                  onPressed: () => Scaffold.of(inner).openDrawer(),
                ),
              ),
            Expanded(
              child: Text(
                current.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontWeight: FontWeight.w700, color: ink),
              ),
            ),
            if (loading)
              const SizedBox(
                width: 18,
                height: 18,
                child: CircularProgressIndicator(strokeWidth: 2, color: violet),
              ),
            if (!wide)
              Builder(
                builder: (inner) => IconButton(
                  icon: const Icon(Icons.tune_rounded, color: muted),
                  onPressed: () => Scaffold.of(inner).openEndDrawer(),
                ),
              ),
          ],
        ),
      ),
      if (error != null)
        Container(
          width: double.infinity,
          color: const Color(0xffffeef0),
          padding: const EdgeInsets.all(10),
          child: Text(
            error!,
            textAlign: TextAlign.center,
            style: const TextStyle(color: Color(0xffb63c4d), fontSize: 12),
          ),
        ),
      if (current.messages.isEmpty)
        _welcome()
      else
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.symmetric(vertical: 14),
            itemCount: current.messages.length,
            itemBuilder: (_, index) => _messageBubble(current.messages[index]),
          ),
        ),
      _composer(),
    ],
  );

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= 900;
    return Scaffold(
      backgroundColor: canvas,
      drawer: wide ? null : Drawer(child: _chatSidebar()),
      endDrawer: wide ? null : Drawer(child: _settingsSidebar()),
      body: SafeArea(
        child: wide
            ? Row(
                children: [
                  SizedBox(width: 248, child: _chatSidebar()),
                  Expanded(child: _chatArea(true)),
                  SizedBox(width: 264, child: _settingsSidebar()),
                ],
              )
            : _chatArea(false),
      ),
    );
  }
}
