import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../config.dart';
import '../services/api_client.dart';

/// The single settings surface for the app. Device-only preferences stay in
/// SharedPreferences; crawler/token values are validated and persisted by the
/// server through the typed `/settings` API.
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final server = TextEditingController();
  Map<String, dynamic> crawler = {};
  Map<String, dynamic> token = {};
  bool notificationsEnabled = true;
  bool notifyNew = true;
  bool notifyUpdates = true;
  bool quietHours = false;
  bool loading = true;
  bool saving = false;
  String quietStart = '22:00';
  String quietEnd = '07:00';
  String? error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    server.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final prefs = await SharedPreferences.getInstance();
    server.text = prefs.getString('server') ?? defaultServer;
    notificationsEnabled = prefs.getBool('notifications_enabled') ?? true;
    notifyNew = prefs.getBool('notify_new_results') ?? true;
    notifyUpdates = prefs.getBool('notify_updates') ?? true;
    quietHours = prefs.getBool('quiet_hours_enabled') ?? false;
    quietStart = prefs.getString('quiet_hours_start') ?? '22:00';
    quietEnd = prefs.getString('quiet_hours_end') ?? '07:00';
    try {
      final snapshot = await ApiClient.getSettings();
      final sections = (snapshot['sections'] as Map?) ?? const {};
      crawler = Map<String, dynamic>.from((sections['crawler'] as Map?) ?? {});
      token = Map<String, dynamic>.from((sections['token'] as Map?) ?? {});
    } catch (value) {
      error = '$value';
    }
    if (mounted) setState(() => loading = false);
  }

  Future<void> _setLocal(String key, bool value) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(key, value);
    if (!mounted) return;
    setState(() {
      if (key == 'notifications_enabled') notificationsEnabled = value;
      if (key == 'notify_new_results') notifyNew = value;
      if (key == 'notify_updates') notifyUpdates = value;
      if (key == 'quiet_hours_enabled') quietHours = value;
    });
  }

  Future<void> _pickQuietTime(bool start) async {
    final raw = start ? quietStart : quietEnd;
    final parts = raw.split(':');
    final initial = TimeOfDay(
      hour: int.tryParse(parts.first) ?? (start ? 22 : 7),
      minute: int.tryParse(parts.length > 1 ? parts[1] : '0') ?? 0,
    );
    final picked = await showTimePicker(context: context, initialTime: initial);
    if (picked == null) return;
    final value =
        '${picked.hour.toString().padLeft(2, '0')}:${picked.minute.toString().padLeft(2, '0')}';
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(
      start ? 'quiet_hours_start' : 'quiet_hours_end',
      value,
    );
    if (!mounted) return;
    setState(() {
      if (start) {
        quietStart = value;
      } else {
        quietEnd = value;
      }
    });
  }

  Future<void> _saveServer() async {
    final value = server.text.trim();
    final uri = Uri.tryParse(value);
    if (uri == null ||
        !['http', 'https'].contains(uri.scheme) ||
        uri.host.isEmpty) {
      _toast('To‘g‘ri server manzilini kiriting');
      return;
    }
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('server', value);
    try {
      await ApiClient.getSettings();
      _toast('Server manzili saqlandi va ulanish tekshirildi');
    } catch (value) {
      _toast('Manzil saqlandi, lekin serverga ulanib bo‘lmadi: $value');
    }
  }

  Future<void> _editSection(String section) async {
    final source = Map<String, dynamic>.from(
      section == 'crawler' ? crawler : token,
    );
    final controllers = <String, TextEditingController>{};
    final boolKeys = <String>{};
    for (final entry in source.entries) {
      if (entry.value is bool) {
        boolKeys.add(entry.key);
      } else {
        controllers[entry.key] = TextEditingController(text: '${entry.value}');
      }
    }
    final result = await showDialog<Map<String, dynamic>>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (dialogContext, setDialogState) => AlertDialog(
          title: Text(
            section == 'crawler' ? 'Crawler sozlamalari' : 'Token boshqaruvi',
          ),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                for (final key in boolKeys)
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(_label(key)),
                    value: source[key] == true,
                    onChanged: (value) =>
                        setDialogState(() => source[key] = value),
                  ),
                for (final entry in controllers.entries)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: TextField(
                      controller: entry.value,
                      keyboardType: TextInputType.number,
                      decoration: InputDecoration(
                        labelText: _label(entry.key),
                        helperText: _hint(entry.key),
                      ),
                    ),
                  ),
                Text(
                  'Qiymatlar serverda tekshiriladi. Noto‘g‘ri qiymat saqlanmaydi.',
                  style: TextStyle(
                    fontSize: 11,
                    color: Theme.of(dialogContext).colorScheme.onSurfaceVariant,
                  ),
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
                for (final entry in controllers.entries) {
                  final parsed = int.tryParse(entry.value.text.trim());
                  if (parsed == null) {
                    _toast('${_label(entry.key)} son bo‘lishi kerak');
                    return;
                  }
                  source[entry.key] = parsed;
                }
                Navigator.pop(dialogContext, source);
              },
              child: const Text('Saqlash'),
            ),
          ],
        ),
      ),
    );
    for (final controller in controllers.values) {
      controller.dispose();
    }
    if (result == null) return;
    setState(() => saving = true);
    try {
      final snapshot = await ApiClient.updateSettings({section: result});
      final sections = (snapshot['sections'] as Map?) ?? const {};
      setState(() {
        if (section == 'crawler') {
          crawler = Map<String, dynamic>.from(
            (sections['crawler'] as Map?) ?? result,
          );
        } else {
          token = Map<String, dynamic>.from(
            (sections['token'] as Map?) ?? result,
          );
        }
      });
      _toast('Sozlamalar saqlandi');
    } catch (value) {
      _toast('$value');
    } finally {
      if (mounted) setState(() => saving = false);
    }
  }

  Future<void> _resetServerSettings() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Standartga qaytarilsinmi?'),
        content: const Text(
          'Crawler va token sozlamalari server default qiymatlariga qaytadi.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Bekor'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Qaytarish'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    try {
      final snapshot = await ApiClient.resetSettings();
      final sections = (snapshot['sections'] as Map?) ?? const {};
      setState(() {
        crawler = Map<String, dynamic>.from(
          (sections['crawler'] as Map?) ?? {},
        );
        token = Map<String, dynamic>.from((sections['token'] as Map?) ?? {});
      });
      _toast('Server sozlamalari standartga qaytarildi');
    } catch (value) {
      _toast('$value');
    }
  }

  String _label(String key) {
    const labels = {
      'max_pages': 'Maksimal sahifa',
      'max_depth': 'Qidiruv chuqurligi',
      'max_bytes': 'Maksimal sahifa hajmi (bayt)',
      'links_per_page': 'Har sahifadagi linklar',
      'recheck_hours': 'Qayta tekshirish (soat)',
      'timeout_seconds': 'Timeout (sekund)',
      'browser_enabled': 'Browser render',
      'browser_wait_ms': 'JS kutish (ms)',
      'discovery_recheck_hours': 'Manbalarni qayta izlash (soat)',
      'daily_budget': 'Kunlik token limiti',
      'monthly_budget': 'Oylik token limiti',
      'max_output': 'AI javob limiti',
    };
    return labels[key] ?? key;
  }

  String _hint(String key) {
    if (key == 'max_pages') return '1–500';
    if (key == 'max_depth') return '0–3';
    if (key == 'timeout_seconds') return '5–60';
    if (key == 'browser_wait_ms') return '0–5000';
    return '';
  }

  void _toast(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Widget _sectionCard(
    String title,
    String subtitle,
    IconData icon,
    Widget child,
  ) => Card(
    margin: const EdgeInsets.only(bottom: 12),
    child: Padding(
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, color: Theme.of(context).colorScheme.primary),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontWeight: FontWeight.w800,
                        fontSize: 16,
                      ),
                    ),
                    Text(
                      subtitle,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                        fontSize: 12,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          child,
        ],
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Scaffold(
        backgroundColor: Theme.of(context).scaffoldBackgroundColor,
        appBar: AppBar(
          title: const Text('Sozlamalar'),
          actions: [
            IconButton(
              onPressed: loading ? null : _load,
              icon: const Icon(Icons.refresh_rounded),
            ),
          ],
        ),
        body: loading
            ? const Center(child: CircularProgressIndicator())
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView(
                  padding: const EdgeInsets.all(14),
                  children: [
                    if (error != null)
                      _sectionCard(
                        'Ulanish holati',
                        error!,
                        Icons.warning_amber_rounded,
                        const SizedBox.shrink(),
                      ),
                    _sectionCard(
                      'Server ulanishi',
                      'Agent va crawler ishlaydigan kompyuter manzili',
                      Icons.lan_rounded,
                      Column(
                        children: [
                          TextField(
                            controller: server,
                            keyboardType: TextInputType.url,
                            decoration: const InputDecoration(
                              labelText: 'Server URL',
                              hintText: 'http://192.168.8.103:8080',
                            ),
                          ),
                          const SizedBox(height: 8),
                          Align(
                            alignment: Alignment.centerRight,
                            child: FilledButton.icon(
                              onPressed: saving ? null : _saveServer,
                              icon: const Icon(Icons.check_circle_outline),
                              label: const Text('Saqlash va tekshirish'),
                            ),
                          ),
                        ],
                      ),
                    ),
                    _sectionCard(
                      'Bildirishnomalar',
                      'Yangi va o‘zgargan natijalarni telefonda ko‘rsatish',
                      Icons.notifications_none_rounded,
                      Column(
                        children: [
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: const Text('Bildirishnomalar'),
                            value: notificationsEnabled,
                            onChanged: (value) =>
                                _setLocal('notifications_enabled', value),
                          ),
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: const Text('Yangi natijalar'),
                            value: notifyNew,
                            onChanged: notificationsEnabled
                                ? (value) =>
                                      _setLocal('notify_new_results', value)
                                : null,
                          ),
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: const Text('O‘zgargan natijalar'),
                            value: notifyUpdates,
                            onChanged: notificationsEnabled
                                ? (value) => _setLocal('notify_updates', value)
                                : null,
                          ),
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: const Text('Tinch vaqt'),
                            subtitle: Text(
                              '$quietStart – $quietEnd oralig‘ida bildirishnoma chiqmaydi',
                            ),
                            value: quietHours,
                            onChanged: (value) =>
                                _setLocal('quiet_hours_enabled', value),
                          ),
                          if (quietHours)
                            Row(
                              children: [
                                Expanded(
                                  child: OutlinedButton.icon(
                                    onPressed: () => _pickQuietTime(true),
                                    icon: const Icon(
                                      Icons.nightlight_round,
                                      size: 17,
                                    ),
                                    label: Text(quietStart),
                                  ),
                                ),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: OutlinedButton.icon(
                                    onPressed: () => _pickQuietTime(false),
                                    icon: const Icon(
                                      Icons.wb_sunny_outlined,
                                      size: 17,
                                    ),
                                    label: Text(quietEnd),
                                  ),
                                ),
                              ],
                            ),
                        ],
                      ),
                    ),
                    _sectionCard(
                      'Crawler',
                      '${crawler['max_pages'] ?? 30} sahifa · ${crawler['max_depth'] ?? 1} depth',
                      Icons.travel_explore_rounded,
                      Align(
                        alignment: Alignment.centerRight,
                        child: OutlinedButton.icon(
                          onPressed: saving
                              ? null
                              : () => _editSection('crawler'),
                          icon: const Icon(Icons.tune_rounded),
                          label: const Text('Barcha crawler sozlamalari'),
                        ),
                      ),
                    ),
                    _sectionCard(
                      'Token boshqaruvi',
                      '${token['daily_budget'] ?? 100000} / kun · max ${token['max_output'] ?? 2048}',
                      Icons.token_rounded,
                      Align(
                        alignment: Alignment.centerRight,
                        child: OutlinedButton.icon(
                          onPressed: saving
                              ? null
                              : () => _editSection('token'),
                          icon: const Icon(Icons.tune_rounded),
                          label: const Text('Barcha token sozlamalari'),
                        ),
                      ),
                    ),
                    const SizedBox(height: 4),
                    TextButton.icon(
                      onPressed: _resetServerSettings,
                      icon: const Icon(Icons.restart_alt_rounded),
                      label: const Text(
                        'Server sozlamalarini standartga qaytarish',
                      ),
                    ),
                  ],
                ),
              ),
      ),
    );
  }
}
