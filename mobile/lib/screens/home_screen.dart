import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../services/api_client.dart';
import 'settings_screen.dart';
import '../theme/app_theme.dart';

class _ChatMessage {
  _ChatMessage({
    required this.user,
    required this.text,
    this.sources = const [],
    this.automation,
    this.visual,
  });
  final bool user;
  final String text;
  final List<dynamic> sources;
  Map<String, dynamic>? automation;
  Map<String, dynamic>? visual;

  Map<String, dynamic> toJson() => {
    'user': user,
    'text': text,
    'sources': sources,
    if (automation != null) 'automation': automation,
    if (visual != null) 'visual': visual,
  };

  factory _ChatMessage.fromJson(Map<String, dynamic> json) => _ChatMessage(
    user: json['user'] == true,
    text: '${json['text'] ?? ''}',
    sources: (json['sources'] as List?)?.toList() ?? const [],
    automation: json['automation'] is Map
        ? Map<String, dynamic>.from(json['automation'] as Map)
        : null,
    visual: json['visual'] is Map
        ? Map<String, dynamic>.from(json['visual'] as Map)
        : null,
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

class _AnimatedMessage extends StatefulWidget {
  const _AnimatedMessage({required this.child, super.key});

  final Widget child;

  @override
  State<_AnimatedMessage> createState() => _AnimatedMessageState();
}

class _AnimatedMessageState extends State<_AnimatedMessage>
    with SingleTickerProviderStateMixin {
  late final AnimationController controller = AnimationController(
    vsync: this,
    duration: AppMotion.normal,
  )..forward();
  late final Animation<double> opacity = CurvedAnimation(
    parent: controller,
    curve: AppMotion.curve,
  );
  late final Animation<Offset> slide = Tween<Offset>(
    begin: const Offset(0, .06),
    end: Offset.zero,
  ).animate(CurvedAnimation(parent: controller, curve: AppMotion.curve));

  @override
  void dispose() {
    controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
    opacity: opacity,
    child: SlideTransition(position: slide, child: widget.child),
  );
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});
  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  // Compatibility aliases keep this screen readable; values live in AppTheme.
  static const ink = AppColors.ink;
  static const muted = AppColors.muted;
  static const violet = AppColors.violet;
  static const canvas = AppColors.canvas;

  final composer = TextEditingController();
  List<_ChatSession> chats = [];
  List<dynamic> tasks = [];
  List<dynamic> memory = [];
  Map<String, dynamic> usage = {};
  Map<String, dynamic> crawlerSettings = {};
  Map<String, dynamic> tokenSettings = {};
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
        ApiClient.getCrawlerSettings().catchError((_) => <String, dynamic>{}),
        ApiClient.getTokenSettings().catchError((_) => <String, dynamic>{}),
      ]);
      if (!mounted) return;
      setState(() {
        tasks = data[0] as List<dynamic>;
        memory = data[1] as List<dynamic>;
        usage = data[2] as Map<String, dynamic>;
        crawlerSettings = data[3] as Map<String, dynamic>;
        tokenSettings = data[4] as Map<String, dynamic>;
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
            automation: answer['automation'] is Map
                ? Map<String, dynamic>.from(answer['automation'] as Map)
                : null,
            visual: answer['visual'] is Map
                ? Map<String, dynamic>.from(answer['visual'] as Map)
                : null,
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
    if (!mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      backgroundColor: AppColors.canvas,
      builder: (_) => const FractionallySizedBox(
        heightFactor: .96,
        child: SettingsScreen(),
      ),
    );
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

  Future<void> _configureCrawler() async {
    final labels = <String, String>{
      'max_pages': 'Maksimal sahifa',
      'max_depth': 'Qidiruv chuqurligi',
      'links_per_page': 'Har sahifadagi linklar',
      'max_bytes': 'Maksimal sahifa hajmi (bayt)',
      'browser_enabled': 'Browser render (0 yoki 1)',
      'browser_wait_ms': 'JS kutish (millisekund)',
      'discovery_recheck_hours': 'Yangi manbalarni qidirish (soat)',
      'recheck_hours': 'Qayta tekshirish (soat)',
      'timeout_seconds': 'Timeout (sekund)',
    };
    final controllers = <String, TextEditingController>{
      for (final key in labels.keys)
        key: TextEditingController(text: '${crawlerSettings[key] ?? ''}'),
    };
    final value = await showDialog<Map<String, int>>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Crawler sozlamalari'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final entry in labels.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: TextField(
                    controller: controllers[entry.key],
                    keyboardType: TextInputType.number,
                    decoration: InputDecoration(labelText: entry.value),
                  ),
                ),
              const Text(
                'Qiymatlar serverda saqlanadi va keyingi task ishga tushishida ishlaydi.',
                style: TextStyle(fontSize: 11, color: muted),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            onPressed: () {
              final parsed = <String, int>{};
              for (final key in labels.keys) {
                final number = int.tryParse(controllers[key]!.text.trim());
                if (number == null) return;
                parsed[key] = number;
              }
              Navigator.pop(dialogContext, parsed);
            },
            child: const Text('Saqlash'),
          ),
        ],
      ),
    );
    for (final controller in controllers.values) {
      controller.dispose();
    }
    if (value == null) return;
    try {
      await ApiClient.updateCrawlerSettings(value);
      await refresh();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Crawler sozlamalari saqlandi')),
        );
      }
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$error')));
      }
    }
  }

  Future<void> _configureTokens() async {
    final labels = <String, String>{
      'daily_budget': 'Kunlik token limiti',
      'monthly_budget': 'Oylik token limiti',
      'max_output': 'Bitta AI javobining max tokeni',
    };
    final controllers = <String, TextEditingController>{
      for (final key in labels.keys)
        key: TextEditingController(text: '${tokenSettings[key] ?? ''}'),
    };
    final value = await showDialog<Map<String, int>>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Token boshqaruvi'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              for (final entry in labels.entries)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: TextField(
                    controller: controllers[entry.key],
                    keyboardType: TextInputType.number,
                    decoration: InputDecoration(labelText: entry.value),
                  ),
                ),
              const Text(
                'Limit oshsa yangi AI chaqiruvi boshlanmaydi; mavjud tasklar retry orqali davom etadi.',
                style: TextStyle(fontSize: 11, color: muted),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            onPressed: () {
              final parsed = <String, int>{};
              for (final key in labels.keys) {
                final number = int.tryParse(controllers[key]!.text.trim());
                if (number == null) return;
                parsed[key] = number;
              }
              Navigator.pop(dialogContext, parsed);
            },
            child: const Text('Saqlash'),
          ),
        ],
      ),
    );
    for (final controller in controllers.values) {
      controller.dispose();
    }
    if (value == null) return;
    try {
      await ApiClient.updateTokenSettings(value);
      await refresh();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Token sozlamalari saqlandi')),
        );
      }
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$error')));
      }
    }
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
                            tileColor: AppColors.canvas,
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

  String _taskDate(dynamic value) {
    final seconds = value is num ? value.toDouble() : double.tryParse('$value');
    if (seconds == null || seconds <= 0) return '—';
    final date = DateTime.fromMillisecondsSinceEpoch((seconds * 1000).round());
    return '${date.day.toString().padLeft(2, '0')}.${date.month.toString().padLeft(2, '0')} '
        '${date.hour.toString().padLeft(2, '0')}:${date.minute.toString().padLeft(2, '0')}';
  }

  Future<bool> _confirmDeleteTask(Map<String, dynamic> task) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Taskni o‘chirish?'),
        content: Text(
          '“${task['query'] ?? 'Bu task'}” o‘chiriladi. Uning natijalari va cache yozuvlari ham tozalanadi.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: AppColors.danger),
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('O‘chirish'),
          ),
        ],
      ),
    );
    return confirmed == true;
  }

  Future<void> _showTaskDetails(Map<String, dynamic> task) async {
    await showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (sheetContext) {
        final active = task['active'] == 1;
        return SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(22, 8, 22, 28),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      active ? Icons.radar_rounded : Icons.pause_circle_outline,
                      color: active ? AppColors.mint : muted,
                    ),
                    const SizedBox(width: 10),
                    const Expanded(
                      child: Text(
                        'Task tafsilotlari',
                        style: TextStyle(
                          fontSize: 21,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                    Text(
                      '#${task['id']}',
                      style: const TextStyle(color: muted),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                Text(
                  '${task['query'] ?? ''}',
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 14),
                _taskInfoRow('Holat', active ? 'Faol' : 'To‘xtatilgan'),
                _taskInfoRow('Qobiliyat', '${task['capability'] ?? 'auto'}'),
                _taskInfoRow(
                  'Interval',
                  'Har ${task['interval_hours'] ?? 24} soat',
                ),
                _taskInfoRow('Ishlash soni', '${task['run_count'] ?? 0} marta'),
                _taskInfoRow('Xatolar', '${task['failure_count'] ?? 0} ta'),
                _taskInfoRow(
                  'Oxirgi ishga tushish',
                  _taskDate(task['last_run']),
                ),
                _taskInfoRow(
                  'Keyingi ishga tushish',
                  _taskDate(task['next_run']),
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: () async {
                          try {
                            await ApiClient.taskAction(
                              task['id'] as int,
                              active ? 'pause' : 'resume',
                            );
                            if (mounted) await refresh();
                            if (sheetContext.mounted) {
                              Navigator.pop(sheetContext);
                            }
                          } catch (error) {
                            if (mounted) {
                              _showError('$error');
                            }
                          }
                        },
                        icon: Icon(
                          active
                              ? Icons.pause_rounded
                              : Icons.play_arrow_rounded,
                        ),
                        label: Text(active ? 'To‘xtatish' : 'Davom ettirish'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: AppColors.danger,
                        ),
                        onPressed: () async {
                          if (!await _confirmDeleteTask(task)) return;
                          try {
                            await _deleteTask(task['id'] as int);
                            if (sheetContext.mounted) {
                              Navigator.pop(sheetContext);
                            }
                          } catch (error) {
                            if (mounted) {
                              _showError('$error');
                            }
                          }
                        },
                        icon: const Icon(Icons.delete_outline_rounded),
                        label: const Text('O‘chirish'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _taskInfoRow(String label, String value) => Padding(
    padding: const EdgeInsets.only(bottom: 7),
    child: Row(
      children: [
        SizedBox(
          width: 150,
          child: Text(label, style: const TextStyle(color: muted)),
        ),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
        ),
      ],
    ),
  );

  void _showError(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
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
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$error')));
      }
    }
  }

  Future<void> _showTasksPanel() async {
    await refresh();
    if (!mounted) return;
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (sheetContext) => StatefulBuilder(
        builder: (sheetContext, change) => SafeArea(
          child: SizedBox(
            height: MediaQuery.sizeOf(sheetContext).height * .72,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(22, 8, 16, 4),
                  child: Row(
                    children: [
                      const Expanded(
                        child: Text(
                          'Tasklarni kuzatish',
                          style: TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: ink,
                          ),
                        ),
                      ),
                      IconButton(
                        tooltip: 'Yangilash',
                        onPressed: () async {
                          await refresh();
                          change(() {});
                        },
                        icon: const Icon(Icons.refresh_rounded),
                      ),
                    ],
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(22, 0, 22, 16),
                  child: Text(
                    '${tasks.where((task) => task['active'] == 1).length} ta faol · ${tasks.length} ta jami',
                    style: const TextStyle(color: muted),
                  ),
                ),
                Expanded(
                  child: tasks.isEmpty
                      ? Center(
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              const Text(
                                'Hali task yo‘q',
                                style: TextStyle(color: muted),
                              ),
                              const SizedBox(height: 10),
                              OutlinedButton.icon(
                                onPressed: () {
                                  Navigator.pop(sheetContext);
                                  _createTask();
                                },
                                icon: const Icon(Icons.add_rounded),
                                label: const Text('Task yaratish'),
                              ),
                            ],
                          ),
                        )
                      : ListView.separated(
                          padding: const EdgeInsets.symmetric(horizontal: 18),
                          itemCount: tasks.length,
                          separatorBuilder: (_, __) =>
                              const SizedBox(height: 8),
                          itemBuilder: (_, index) {
                            final task = Map<String, dynamic>.from(
                              tasks[index] as Map,
                            );
                            final active = task['active'] == 1;
                            return ListTile(
                              onTap: () => _showTaskDetails(task),
                              tileColor: AppColors.canvas,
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
                                tooltip: 'O‘chirish',
                                icon: const Icon(
                                  Icons.delete_outline_rounded,
                                  color: muted,
                                ),
                                onPressed: () async {
                                  if (!await _confirmDeleteTask(task)) return;
                                  try {
                                    await _deleteTask(task['id'] as int);
                                    change(() {});
                                  } catch (error) {
                                    if (mounted) _showError('$error');
                                  }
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
              const SizedBox(height: 14),
              Text(
                'Kunlik qoldiq: ${usage['budget']?['daily_remaining'] ?? '—'} token',
                style: const TextStyle(color: muted, fontSize: 12),
              ),
              const SizedBox(height: 4),
              Text(
                'Oylik qoldiq: ${usage['budget']?['monthly_remaining'] ?? '—'} token',
                style: const TextStyle(color: muted, fontSize: 12),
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
        colors: [AppColors.avatarStart, AppColors.avatarEnd],
      ),
      borderRadius: BorderRadius.circular(small ? 10 : 12),
      boxShadow: [
        BoxShadow(
          color: AppColors.violet.withValues(alpha: .18),
          blurRadius: small ? 8 : 14,
          offset: const Offset(0, 5),
        ),
      ],
    ),
    child: Icon(
      Icons.auto_awesome_rounded,
      color: AppColors.white,
      size: small ? 16 : 20,
    ),
  );

  Widget _chatSidebar() => Container(
    color: AppColors.white,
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
              foregroundColor: AppColors.white,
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
            itemBuilder: (_, index) => AnimatedContainer(
              duration: AppMotion.fast,
              curve: AppMotion.curve,
              decoration: BoxDecoration(
                color: index == selectedChat ? AppColors.violetSoft : null,
                borderRadius: BorderRadius.circular(12),
              ),
              child: ListTile(
                dense: true,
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
    color: AppColors.white,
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
          Icons.token_rounded,
          'Token boshqaruvi',
          '${tokenSettings['daily_budget'] ?? 100000} / kun',
          _configureTokens,
        ),
        _menuTile(
          Icons.tune_rounded,
          'Sozlamalar',
          'Server va ulanish',
          configure,
        ),
        _menuTile(
          Icons.travel_explore_rounded,
          'Crawler sozlamalari',
          '${crawlerSettings['max_pages'] ?? 30} sahifa / ${crawlerSettings['max_depth'] ?? 1} depth',
          _configureCrawler,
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
              Icon(Icons.circle, color: AppColors.mint, size: 9),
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
        color: AppColors.violetSoft,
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
    child: TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.0, end: 1.0),
      duration: AppMotion.slow,
      curve: AppMotion.curve,
      builder: (context, value, child) => Opacity(
        opacity: value,
        child: Transform.translate(
          offset: Offset(0, 18 * (1 - value)),
          child: child,
        ),
      ),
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
    ),
  );

  Widget _suggestion(IconData icon, String title, String prompt) =>
      TweenAnimationBuilder<double>(
        tween: Tween(begin: .94, end: 1),
        duration: AppMotion.slow,
        curve: AppMotion.curve,
        builder: (context, scale, child) =>
            Transform.scale(scale: scale, child: child),
        child: InkWell(
          onTap: () => _send(prompt),
          borderRadius: BorderRadius.circular(15),
          child: Container(
            constraints: const BoxConstraints(maxWidth: 215),
            padding: const EdgeInsets.all(13),
            decoration: BoxDecoration(
              color: AppColors.white,
              borderRadius: BorderRadius.circular(15),
              border: Border.all(color: AppColors.chipBorder),
              boxShadow: [
                BoxShadow(
                  color: AppColors.ink.withValues(alpha: .035),
                  blurRadius: 14,
                  offset: const Offset(0, 6),
                ),
              ],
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
                color: isUser ? violet : AppColors.white,
                borderRadius: BorderRadius.only(
                  topLeft: const Radius.circular(18),
                  topRight: const Radius.circular(18),
                  bottomLeft: Radius.circular(isUser ? 18 : 4),
                  bottomRight: Radius.circular(isUser ? 4 : 18),
                ),
                border: isUser ? null : Border.all(color: AppColors.line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    message.text,
                    style: TextStyle(
                      color: isUser ? AppColors.white : ink,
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
                  if (!isUser && message.visual != null)
                    ..._visualBlocks(
                      message.visual!,
                      message.sources.isNotEmpty,
                    ),
                  if (!isUser && message.automation != null) ...[
                    const SizedBox(height: 12),
                    OutlinedButton.icon(
                      onPressed: () => _confirmMonitoring(message),
                      icon: const Icon(Icons.schedule_rounded, size: 17),
                      label: Text(
                        '${message.automation!['label'] ?? 'Monitoring yaratish'}',
                      ),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: violet,
                        side: const BorderSide(color: AppColors.violet),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(AppRadius.md),
                        ),
                      ),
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

  List<Widget> _visualBlocks(Map<String, dynamic> visual, bool hasSources) {
    final blocks =
        (visual['blocks'] as List?)?.whereType<Map>().toList() ?? const [];
    final widgets = <Widget>[];
    for (final raw in blocks) {
      final block = Map<String, dynamic>.from(raw);
      final type = block['type'];
      if (type == 'table') {
        final rows =
            (block['rows'] as List?)?.whereType<Map>().toList() ?? const [];
        widgets.add(
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Container(
              width: double.infinity,
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: AppColors.canvas,
                borderRadius: BorderRadius.circular(AppRadius.md),
                border: Border.all(color: AppColors.chipBorder),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '${block['title'] ?? 'Natijalar'}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w800,
                      color: ink,
                      fontSize: 12,
                    ),
                  ),
                  const SizedBox(height: 7),
                  ...rows.take(7).map((rawRow) {
                    final cells =
                        (rawRow['cells'] as List?)
                            ?.map((cell) => '$cell')
                            .toList() ??
                        const <String>[];
                    return Padding(
                      padding: const EdgeInsets.symmetric(vertical: 5),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            flex: 3,
                            child: Text(
                              cells.isNotEmpty ? cells[0] : 'Manba',
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                color: ink,
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            flex: 2,
                            child: Text(
                              cells.length > 1 ? cells[1] : '',
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 10,
                                color: muted,
                              ),
                            ),
                          ),
                        ],
                      ),
                    );
                  }),
                ],
              ),
            ),
          ),
        );
      } else if (type == 'video') {
        final items =
            (block['items'] as List?)?.whereType<Map>().toList() ?? const [];
        widgets.add(
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: Wrap(
              spacing: 6,
              runSpacing: 6,
              children: items.take(4).map((rawItem) {
                final item = Map<String, dynamic>.from(rawItem);
                return ActionChip(
                  avatar: const Icon(
                    Icons.play_circle_outline_rounded,
                    size: 17,
                    color: violet,
                  ),
                  label: Text(
                    '${item['title'] ?? 'Video'}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 11),
                  ),
                  onPressed: () => _openUrl('${item['url'] ?? ''}'),
                );
              }).toList(),
            ),
          ),
        );
      } else if (type == 'links' && !hasSources) {
        final items =
            (block['items'] as List?)?.whereType<Map>().toList() ?? const [];
        widgets.add(
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: Wrap(
              spacing: 6,
              runSpacing: 6,
              children: items.take(6).map((rawItem) {
                final item = Map<String, dynamic>.from(rawItem);
                return ActionChip(
                  avatar: const Icon(Icons.link_rounded, size: 14),
                  label: Text(
                    '${item['title'] ?? 'Manba'}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 11),
                  ),
                  onPressed: () => _openUrl('${item['url'] ?? ''}'),
                );
              }).toList(),
            ),
          ),
        );
      }
    }
    return widgets;
  }

  Future<void> _confirmMonitoring(_ChatMessage message) async {
    final plan = message.automation;
    if (plan == null) return;
    final query = '${plan['query'] ?? ''}'.trim();
    final capability = '${plan['capability'] ?? 'auto'}';
    final interval = (plan['interval_hours'] as num?)?.toInt() ?? 24;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Monitoring yaratilsinmi?'),
        content: Text(
          'Friday bu so‘rovni har $interval soatda qayta bajaradi va yangi natija chiqsa xabar beradi:\n\n$query',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Bekor qilish'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Tasdiqlash'),
          ),
        ],
      ),
    );
    if (confirmed != true || query.length < 3) return;
    try {
      await ApiClient.createTask(query, interval, capability: capability);
      if (!mounted) return;
      setState(() => message.automation = null);
      await _saveChats();
      await refresh();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Monitoring task yaratildi')),
        );
      }
    } catch (error) {
      if (mounted)
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('$error')));
    }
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
          color: AppColors.white,
          borderRadius: BorderRadius.circular(22),
          border: Border.all(color: AppColors.border),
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
                icon: AnimatedSwitcher(
                  duration: AppMotion.fast,
                  transitionBuilder: (child, animation) =>
                      ScaleTransition(scale: animation, child: child),
                  child: sending
                      ? const SizedBox(
                          key: ValueKey('sending'),
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: AppColors.white,
                          ),
                        )
                      : const Icon(
                          Icons.arrow_upward_rounded,
                          key: ValueKey('send'),
                          size: 19,
                        ),
                ),
                style: IconButton.styleFrom(
                  backgroundColor: violet,
                  foregroundColor: AppColors.white,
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
          color: AppColors.white,
          border: Border(bottom: BorderSide(color: AppColors.line)),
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
              child: AnimatedSwitcher(
                duration: AppMotion.normal,
                transitionBuilder: (child, animation) => FadeTransition(
                  opacity: animation,
                  child: SlideTransition(
                    position: Tween<Offset>(
                      begin: const Offset(0, .15),
                      end: Offset.zero,
                    ).animate(animation),
                    child: child,
                  ),
                ),
                child: Text(
                  current.title,
                  key: ValueKey(current.id),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontWeight: FontWeight.w700,
                    color: ink,
                  ),
                ),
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
          color: AppColors.dangerSoft,
          padding: const EdgeInsets.all(10),
          child: Text(
            error!,
            textAlign: TextAlign.center,
            style: const TextStyle(color: AppColors.danger, fontSize: 12),
          ),
        ),
      if (current.messages.isEmpty)
        _welcome()
      else
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.symmetric(vertical: 14),
            itemCount: current.messages.length,
            itemBuilder: (_, index) => _AnimatedMessage(
              key: ValueKey(
                '${current.id}-${current.messages[index].text}-$index',
              ),
              child: _messageBubble(current.messages[index]),
            ),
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
