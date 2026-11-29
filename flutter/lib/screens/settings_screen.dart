import 'dart:io';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/settings_service.dart';
import '../services/telemetry_service.dart';
import '../services/mission_service.dart';
import '../services/local_log.dart';
import 'package:share_plus/share_plus.dart';
import '../widgets/pin_dialog.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late TextEditingController _serverCtrl;
  late TextEditingController _apiKeyCtrl;
  late TextEditingController _callsignCtrl;
  late String _callsignShown;    // znak pokazany po otwarciu — wysyłamy tylko zmieniony
  late TextEditingController _minVoltCtrl;
  late TextEditingController _loraFreqCtrl;
  late int _minSats;
  late int _loraSf;
  bool _apiKeyVisible = false;
  bool _saved = false;

  @override
  void initState() {
    super.initState();
    final s = context.read<SettingsService>();
    _serverCtrl   = TextEditingController(text: s.serverUrl);
    _apiKeyCtrl   = TextEditingController(text: s.apiKey);
    final ms = context.read<MissionService>();
    _callsignShown = ms.desiredCallsign ?? ms.info?.cs ?? s.callsign;
    _callsignCtrl = TextEditingController(text: _callsignShown);
    _minVoltCtrl  = TextEditingController(text: s.minVoltage.toStringAsFixed(1));
    _loraFreqCtrl = TextEditingController(text: s.loraFreq.toStringAsFixed(1));
    _minSats = s.minSats;
    _loraSf  = s.loraSf;
  }

  @override
  void dispose() {
    _serverCtrl.dispose();
    _apiKeyCtrl.dispose();
    _callsignCtrl.dispose();
    _minVoltCtrl.dispose();
    _loraFreqCtrl.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!await requirePin(context)) return;
    await context.read<SettingsService>().save(
      serverUrl:  _serverCtrl.text.trim(),
      apiKey:     _apiKeyCtrl.text.trim(),
      callsign:   _callsignCtrl.text.trim().toUpperCase(),
      minVoltage: double.tryParse(_minVoltCtrl.text) ?? 3.5,
      minSats:    _minSats,
      loraFreq:   double.tryParse(_loraFreqCtrl.text) ?? 433.0,
      loraSf:     _loraSf,
    );
    // reconnect telemetry with new server URL
    context.read<TelemetryService>().reconnect();
    final cs = _callsignCtrl.text.trim().toUpperCase();
    if (cs != _callsignShown && mounted) {
      final err = await context.read<MissionService>().setCallsign(cs);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(err ?? 'Znak $cs wysłany — sonda potwierdzi go w beaconie'),
        backgroundColor: err == null ? Colors.green[800] : Colors.red[800],
      ));
      if (err == null) _callsignShown = cs;
    }
    setState(() => _saved = true);
    Future.delayed(const Duration(seconds: 2), () {
      if (mounted) setState(() => _saved = false);
    });
  }

  Future<void> _reset() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: const Color(0xFF161B22),
        title: const Text('Reset ustawień', style: TextStyle(color: Colors.white)),
        content: const Text('Przywrócić domyślne wartości?', style: TextStyle(color: Colors.white70)),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Anuluj')),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Reset', style: TextStyle(color: Colors.redAccent)),
          ),
        ],
      ),
    );
    if (ok == true) {
      if (!await requirePin(context)) return;
      await context.read<SettingsService>().reset();
      final s = context.read<SettingsService>();
      setState(() {
        _serverCtrl.text   = s.serverUrl;
        _apiKeyCtrl.text   = s.apiKey;
        _callsignCtrl.text = s.callsign;
        _minVoltCtrl.text  = s.minVoltage.toStringAsFixed(1);
        _loraFreqCtrl.text = s.loraFreq.toStringAsFixed(1);
        _minSats = s.minSats;
        _loraSf  = s.loraSf;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final svc = context.watch<TelemetryService>();

    return Scaffold(
      backgroundColor: const Color(0xFF0D1117),
      appBar: AppBar(
        backgroundColor: const Color(0xFF161B22),
        title: const Text('Ustawienia', style: TextStyle(color: Colors.white)),
        actions: [
          if (_saved)
            const Padding(
              padding: EdgeInsets.symmetric(horizontal: 16),
              child: Icon(Icons.check_circle, color: Colors.greenAccent),
            ),
          IconButton(
            icon: const Icon(Icons.restart_alt, color: Colors.white54),
            tooltip: 'Reset do domyślnych',
            onPressed: _reset,
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [

          // â”€â”€ Połączenie â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          _Section(
            title: 'Połączenie z serwerem',
            icon: Icons.cloud,
            color: Colors.cyanAccent,
            children: [
              _StatusTile(connected: svc.connected),
              const SizedBox(height: 12),
              _Field(
                label: 'URL serwera',
                hint: 'http://twoj-serwer.pl:8000',
                controller: _serverCtrl,
                icon: Icons.link,
              ),
              const SizedBox(height: 12),
              _Field(
                label: 'API Key',
                hint: 'sekretny-klucz',
                controller: _apiKeyCtrl,
                icon: Icons.key,
                obscure: !_apiKeyVisible,
                suffix: IconButton(
                  icon: Icon(
                    _apiKeyVisible ? Icons.visibility_off : Icons.visibility,
                    color: Colors.white38,
                    size: 18,
                  ),
                  onPressed: () => setState(() => _apiKeyVisible = !_apiKeyVisible),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),

          // â”€â”€ RPi Ground â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          _Section(
            title: 'RPi Ground',
            icon: Icons.router,
            color: Colors.greenAccent,
            children: [
              _InfoTile(
                label: 'WebSocket URL (auto)',
                value: context.watch<SettingsService>().wsUrl,
              ),
              const SizedBox(height: 12),
              _InfoTile(
                label: 'Endpoint telemetrii',
                value: '${context.watch<SettingsService>().serverUrl}/api/telemetry',
              ),
            ],
          ),
          const SizedBox(height: 16),

          // â”€â”€ LoRa â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          _Section(
            title: 'LoRa SX1278',
            icon: Icons.signal_cellular_alt,
            color: Colors.purpleAccent,
            children: [
              const _RadioPicker(),
              const SizedBox(height: 16),
              _Field(
                label: 'Znak wywoławczy sondy',
                hint: 'SP8DEV-1',
                controller: _callsignCtrl,
                icon: Icons.badge,
              ),
              _HintText('Nadawany w każdym beaconie. Po zapisaniu idzie przez stację do sondy'),
            ],
          ),
          const SizedBox(height: 16),

          const _LocalLogs(),
          const SizedBox(height: 16),

          // â”€â”€ Alerty â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          _Section(
            title: 'Alerty',
            icon: Icons.notifications_active,
            color: Colors.redAccent,
            children: [
              _Field(
                label: 'Min. napięcie baterii (V)',
                hint: '3.5',
                controller: _minVoltCtrl,
                icon: Icons.battery_alert,
                keyboardType: TextInputType.number,
              ),
              const SizedBox(height: 16),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text('Min. satelity GPS',
                      style: TextStyle(color: Colors.white70, fontSize: 14)),
                  Row(
                    children: [
                      IconButton(
                        icon: const Icon(Icons.remove, color: Colors.white54),
                        onPressed: _minSats > 1 ? () => setState(() => _minSats--) : null,
                      ),
                      Text('$_minSats',
                          style: const TextStyle(color: Colors.redAccent,
                              fontWeight: FontWeight.bold, fontSize: 16)),
                      IconButton(
                        icon: const Icon(Icons.add, color: Colors.white54),
                        onPressed: _minSats < 12 ? () => setState(() => _minSats++) : null,
                      ),
                    ],
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 16),

          // ── Bezpieczeństwo ──────────────────────────────────────────────────
          _Section(
            title: 'Bezpieczeństwo',
            icon: Icons.lock_outline,
            color: Colors.cyanAccent,
            children: [
              Row(
                children: [
                  const Text(
                    'Kod PIN',
                    style: TextStyle(color: Colors.white70, fontSize: 14),
                  ),
                  const Spacer(),
                  const Text(
                    '••••',
                    style: TextStyle(
                      color: Colors.white38,
                      fontSize: 18,
                      letterSpacing: 4,
                    ),
                  ),
                  const SizedBox(width: 16),
                  SizedBox(
                    height: 32,
                    child: OutlinedButton(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.cyanAccent,
                        side: const BorderSide(
                            color: Colors.cyanAccent, width: 1),
                        shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(8)),
                        padding:
                            const EdgeInsets.symmetric(horizontal: 12),
                      ),
                      onPressed: () => showChangePinDialog(context),
                      child: const Text('Zmień',
                          style: TextStyle(fontSize: 12)),
                    ),
                  ),
                ],
              ),
              _HintText(
                  'Wymagany do wysyłania komend i modyfikacji ustawień'),
            ],
          ),
          const SizedBox(height: 24),

          // â”€â”€ Zapisz â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          SizedBox(
            width: double.infinity,
            height: 50,
            child: ElevatedButton.icon(
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.cyanAccent,
                foregroundColor: Colors.black,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
              ),
              icon: const Icon(Icons.save),
              label: const Text('Zapisz i połącz ponownie',
                  style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
              onPressed: _save,
            ),
          ),
          const SizedBox(height: 32),
        ],
      ),
    );
  }
}


// â”€â”€ Reusable widgets â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _Section extends StatelessWidget {
  final String title;
  final IconData icon;
  final Color color;
  final List<Widget> children;

  const _Section({
    required this.title,
    required this.icon,
    required this.color,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF161B22),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.25)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [
            Icon(icon, color: color, size: 18),
            const SizedBox(width: 8),
            Text(title,
                style: TextStyle(
                    color: color, fontWeight: FontWeight.bold, fontSize: 14)),
          ]),
          const SizedBox(height: 14),
          const Divider(color: Colors.white12, height: 1),
          const SizedBox(height: 14),
          ...children,
        ],
      ),
    );
  }
}

class _Field extends StatelessWidget {
  final String label;
  final String hint;
  final TextEditingController controller;
  final IconData icon;
  final bool obscure;
  final Widget? suffix;
  final TextInputType? keyboardType;

  const _Field({
    required this.label,
    required this.hint,
    required this.controller,
    required this.icon,
    this.obscure = false,
    this.suffix,
    this.keyboardType,
  });

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: controller,
      obscureText: obscure,
      keyboardType: keyboardType,
      style: const TextStyle(color: Colors.white, fontSize: 14),
      decoration: InputDecoration(
        labelText: label,
        hintText: hint,
        labelStyle: const TextStyle(color: Colors.white54),
        hintStyle: const TextStyle(color: Colors.white24),
        prefixIcon: Icon(icon, color: Colors.white38, size: 18),
        suffixIcon: suffix,
        filled: true,
        fillColor: const Color(0xFF0D1117),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: Colors.white12),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: Colors.white12),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: Colors.cyanAccent),
        ),
      ),
    );
  }
}

class _InfoTile extends StatelessWidget {
  final String label;
  final String value;
  const _InfoTile({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(color: Colors.white38, fontSize: 11)),
        const SizedBox(height: 4),
        Text(value,
            style: const TextStyle(
                color: Colors.white70, fontSize: 13, fontFamily: 'monospace')),
      ],
    );
  }
}

class _StatusTile extends StatelessWidget {
  final bool connected;
  const _StatusTile({required this.connected});

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      Icon(
        connected ? Icons.wifi : Icons.wifi_off,
        color: connected ? Colors.greenAccent : Colors.redAccent,
        size: 18,
      ),
      const SizedBox(width: 8),
      Text(
        connected ? 'Połączono z serwerem' : 'Brak połączenia',
        style: TextStyle(
          color: connected ? Colors.greenAccent : Colors.redAccent,
          fontSize: 13,
          fontWeight: FontWeight.w500,
        ),
      ),
    ]);
  }
}

class _HintText extends StatelessWidget {
  final String text;
  const _HintText(this.text);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 6),
      child: Text(text, style: const TextStyle(color: Colors.white24, fontSize: 11)),
    );
  }
}

// Tryb radia: szybkość pakietów zamiast zasięgu — zmienia go stacja w sondzie

class _RadioPicker extends StatelessWidget {
  const _RadioPicker();

  @override
  Widget build(BuildContext context) {
    final svc = context.watch<MissionService>();
    final radio = svc.info?.radio;
    final actual = radio?['actual'] as List?;
    final status = radio == null
        ? 'Stan sondy nieznany (brak danych ze stacji)'
        : radio['scanning'] == true
            ? 'Stacja szuka sondy na innych SF…'
            : radio['pending'] == true
                ? 'Przełączanie…'
                : 'Sonda nadaje teraz: SF${actual?.first}, co ${((actual?.last ?? 0) as num) / 1000} s';
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Tryb radia (szybkość pakietów)', style: TextStyle(color: Colors.white70, fontSize: 14)),
      DropdownButton<String>(
        isExpanded: true,
        dropdownColor: const Color(0xFF161B22),
        value: MissionService.radioProfiles.containsKey(svc.radioProfile) ? svc.radioProfile : null,
        hint: const Text('wybierz', style: TextStyle(color: Colors.white38)),
        items: [
          for (final e in MissionService.radioProfiles.entries)
            DropdownMenuItem(value: e.key, child: Text(e.value, style: const TextStyle(color: Colors.white, fontSize: 13))),
        ],
        onChanged: (p) async {
          if (p == null || !await requirePin(context) || !context.mounted) return;
          final err = await context.read<MissionService>().setRadio(p);
          if (!context.mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(
            content: Text(err ?? 'Wysłane — stacja przełączy sondę i potwierdzi'),
            backgroundColor: err == null ? Colors.green[800] : Colors.red[800],
          ));
        },
      ),
      Text(status, style: const TextStyle(color: Colors.white54, fontSize: 12)),
      const _HintText('Sonda bez kontaktu ze stacją przez 10 min sama wraca do trybu Zasięg'),
    ]);
  }
}

// Logi telemetrii zapisane w pamięci telefonu

class _LocalLogs extends StatefulWidget {
  const _LocalLogs();

  @override
  State<_LocalLogs> createState() => _LocalLogsState();
}

class _LocalLogsState extends State<_LocalLogs> {
  List<File> _files = [];
  String _path = '';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final d = await LocalLog.dir();
    final f = await LocalLog.files();
    if (mounted) setState(() { _path = d.path; _files = f; });
  }

  @override
  Widget build(BuildContext context) {
    final size = _files.fold<int>(0, (s, f) => s + (f.existsSync() ? f.lengthSync() : 0));
    return _Section(
      title: 'Logi w telefonie',
      icon: Icons.save_alt,
      color: Colors.tealAccent,
      children: [
        Text('Każdy pakiet telemetrii zapisuje się w pamięci telefonu (CSV, plik na dzień).',
            style: const TextStyle(color: Colors.white54, fontSize: 12)),
        const SizedBox(height: 6),
        Text('${_files.length} plików, ${(size / 1024).toStringAsFixed(0)} kB',
            style: const TextStyle(color: Colors.white70, fontSize: 13)),
        SelectableText(_path, style: const TextStyle(color: Colors.white38, fontSize: 11)),
        const SizedBox(height: 8),
        Row(children: [
          TextButton.icon(
            onPressed: _files.isEmpty
                ? null
                : () => Share.shareXFiles([for (final f in _files.take(10)) XFile(f.path)],
                    text: 'Logi StratoSTEAM'),
            icon: const Icon(Icons.share, size: 18),
            label: const Text('Udostępnij'),
          ),
          TextButton.icon(onPressed: _load, icon: const Icon(Icons.refresh, size: 18), label: const Text('Odśwież')),
        ]),
      ],
    );
  }
}
