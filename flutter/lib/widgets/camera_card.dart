import 'package:flutter/material.dart';
import 'dart:ui' show FontFeature;
import 'package:provider/provider.dart';
import '../services/camera_service.dart';
import '../services/mission_service.dart';
import 'pin_dialog.dart';

class CameraCard extends StatelessWidget {
  const CameraCard({super.key});

  @override
  Widget build(BuildContext context) {
    final cam = context.watch<CameraService>();

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF161B22),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: Colors.blueAccent.withValues(alpha: 0.25)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // â”€â”€ Nagłówek â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          Row(children: [
            const Icon(Icons.videocam, color: Colors.blueAccent, size: 18),
            const SizedBox(width: 8),
            const Text(
              'Kamera',
              style: TextStyle(
                  color: Colors.blueAccent,
                  fontWeight: FontWeight.bold,
                  fontSize: 14),
            ),
            const SizedBox(width: 10),
            _RecBadge(recording: cam.recording),
            const Spacer(),
            // Toggle nagrywania
            _RecToggle(cam: cam),
          ]),
          const SizedBox(height: 14),

          _PlanSection(cam: cam),
          const SizedBox(height: 14),

          // â”€â”€ Licznik pamięci â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          _DiskBar(cam: cam),
          const SizedBox(height: 14),

          // â”€â”€ Przycisk zdjęcia â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          SizedBox(
            width: double.infinity,
            height: 48,
            child: ElevatedButton.icon(
              style: ElevatedButton.styleFrom(
                backgroundColor: Colors.blueAccent,
                foregroundColor: Colors.white,
                shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(10)),
                elevation: 0,
              ),
              icon: cam.photoLoading
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                          strokeWidth: 2.5, color: Colors.white),
                    )
                  : const Icon(Icons.camera_alt, size: 20),
              label: const Text(
                'Zrób zdjęcie',
                style: TextStyle(fontSize: 15, fontWeight: FontWeight.bold),
              ),
              onPressed: cam.photoLoading
                  ? null
                  : () async {
                      if (!await requirePin(context)) return;
                      cam.requestPhoto();
                    },
            ),
          ),

          const SizedBox(height: 8),
          SizedBox(
            width: double.infinity,
            height: 40,
            child: OutlinedButton.icon(
              icon: const Icon(Icons.camera_outdoor, size: 18),
              label: const Text('Zdjęcie z ESP-CAM'),
              onPressed: cam.photoLoading
                  ? null
                  : () async {
                      if (!await requirePin(context)) return;
                      cam.requestPhoto(cam: 1);
                    },
            ),
          ),

          // Status wysłania żądania
          if (cam.lastPhotoOk != null) ...[
            const SizedBox(height: 6),
            Row(children: [
              Icon(
                cam.lastPhotoOk!
                    ? Icons.check_circle_outline
                    : Icons.error_outline,
                color:
                    cam.lastPhotoOk! ? Colors.greenAccent : Colors.redAccent,
                size: 14,
              ),
              const SizedBox(width: 6),
              Flexible(
                child: Text(
                  cam.lastPhotoOk!
                      ? 'Żądanie wysłane — zdjęcie dotrze za ok. 1 min'
                      : (cam.lastPhotoError ?? 'Błąd wysyłania żądania'),
                  style: TextStyle(
                    color: cam.lastPhotoOk!
                        ? Colors.white38
                        : Colors.redAccent,
                    fontSize: 11,
                  ),
                ),
              ),
            ]),
          ],

          // â”€â”€ Podgląd ostatniego zdjęcia â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          if (cam.latestPhoto != null) ...[
            const SizedBox(height: 12),
            Row(children: [
              const Icon(Icons.image_outlined, color: Colors.white24, size: 13),
              const SizedBox(width: 5),
              Text(
                'Ostatnie zdjęcie • ${_fmtTs(cam.latestPhotoTs)}',
                style: const TextStyle(color: Colors.white38, fontSize: 11),
              ),
            ]),
            const SizedBox(height: 8),
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: Image.memory(
                cam.latestPhoto!,
                width: double.infinity,
                fit: BoxFit.contain,
                gaplessPlayback: true,
              ),
            ),
          ],
          if (cam.photos.isNotEmpty) ...[
            const SizedBox(height: 12),
            _Gallery(cam: cam),
          ],
        ],
      ),
    );
  }

  String _fmtTs(DateTime? ts) {
    if (ts == null) return '—';
    return '${ts.hour.toString().padLeft(2, '0')}:'
        '${ts.minute.toString().padLeft(2, '0')}:'
        '${ts.second.toString().padLeft(2, '0')}';
  }
}


// â”€â”€ Badge REC / STOP â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _RecBadge extends StatelessWidget {
  final bool recording;
  const _RecBadge({required this.recording});

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
        decoration: BoxDecoration(
          color: recording
              ? Colors.redAccent.withValues(alpha: 0.15)
              : Colors.white.withValues(alpha: 0.05),
          borderRadius: BorderRadius.circular(5),
          border: Border.all(
              color: recording
                  ? Colors.redAccent.withValues(alpha: 0.5)
                  : Colors.white12),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          if (recording)
            Container(
              width: 7,
              height: 7,
              margin: const EdgeInsets.only(right: 4),
              decoration: const BoxDecoration(
                  color: Colors.redAccent, shape: BoxShape.circle),
            ),
          Text(
            recording ? 'NAGRYWA' : 'STOP',
            style: TextStyle(
              color: recording ? Colors.redAccent : Colors.white38,
              fontSize: 10,
              fontWeight: FontWeight.bold,
              letterSpacing: 0.5,
            ),
          ),
        ]),
      );
}


// â”€â”€ Przycisk stop / wznów nagrywanie â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _RecToggle extends StatelessWidget {
  final CameraService cam;
  const _RecToggle({required this.cam});

  @override
  Widget build(BuildContext context) => SizedBox(
        height: 34,
        child: ElevatedButton.icon(
          style: ElevatedButton.styleFrom(
            backgroundColor: cam.recording
                ? Colors.redAccent.withValues(alpha: 0.12)
                : Colors.greenAccent.withValues(alpha: 0.12),
            foregroundColor:
                cam.recording ? Colors.redAccent : Colors.greenAccent,
            side: BorderSide(
                color: cam.recording ? Colors.redAccent : Colors.greenAccent,
                width: 1),
            shape:
                RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
            elevation: 0,
            padding: const EdgeInsets.symmetric(horizontal: 12),
          ),
          icon: cam.recLoading
              ? const SizedBox(
                  width: 13,
                  height: 13,
                  child: CircularProgressIndicator(
                      strokeWidth: 1.5, color: Colors.white54),
                )
              : Icon(
                  cam.recording
                      ? Icons.stop_circle_outlined
                      : Icons.fiber_manual_record,
                  size: 15),
          label: Text(
            cam.recording ? 'Zatrzymaj' : 'Wznów',
            style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
          ),
          onPressed: cam.recLoading
              ? null
              : () async {
                  if (!await requirePin(context)) return;
                  cam.setRecording(!cam.recording);
                },
        ),
      );
}


// â”€â”€ Pasek pamięci â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class _DiskBar extends StatelessWidget {
  final CameraService cam;
  const _DiskBar({required this.cam});

  @override
  Widget build(BuildContext context) {
    final hasData = cam.diskTotalGb != null;
    final pct     = (cam.diskUsedPct ?? 0) / 100.0;
    final barColor = pct > 0.9
        ? Colors.redAccent
        : pct > 0.7
            ? Colors.orangeAccent
            : Colors.greenAccent;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(children: [
          const Icon(Icons.storage_outlined, color: Colors.white38, size: 14),
          const SizedBox(width: 6),
          const Text('Pamięć RPi5',
              style: TextStyle(color: Colors.white54, fontSize: 12)),
          const Spacer(),
          Text(
            hasData
                ? '${cam.diskUsedGb!.toStringAsFixed(1)} / '
                  '${cam.diskTotalGb!.toStringAsFixed(1)} GB  '
                  '(${cam.diskUsedPct!.toStringAsFixed(0)}%)'
                : '— / — GB',
            style: TextStyle(
              color: hasData ? barColor : Colors.white24,
              fontSize: 12,
              fontWeight: FontWeight.bold,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ]),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(4),
          child: LinearProgressIndicator(
            value: hasData ? pct.clamp(0.0, 1.0) : null,
            minHeight: 6,
            backgroundColor: Colors.white12,
            valueColor: AlwaysStoppedAnimation(barColor),
          ),
        ),
        if (hasData) ...[
          const SizedBox(height: 4),
          Text(
            'Wolne: ${cam.diskFreeGb!.toStringAsFixed(1)} GB',
            style: const TextStyle(color: Colors.white24, fontSize: 10),
          ),
        ],
      ],
    );
  }
}

// Wszystkie zdjęcia z serwera (także dosłane po powrocie internetu)

class _Gallery extends StatelessWidget {
  final CameraService cam;
  const _Gallery({required this.cam});

  static String _time(int key) {
    final t = DateTime.fromMillisecondsSinceEpoch(key * 1000);
    String two(int v) => v.toString().padLeft(2, '0');
    return '${two(t.day)}.${two(t.month)} ${two(t.hour)}:${two(t.minute)}:${two(t.second)}';
  }

  Widget _image(int key, BoxFit fit) => Image.network(
        cam.photoUrl(key),
        headers: cam.photoHeaders,
        fit: fit,
        gaplessPlayback: true,
        errorBuilder: (_, __, ___) =>
            const Center(child: Icon(Icons.broken_image, color: Colors.white24)),
      );

  void _open(BuildContext context, int key) => showDialog<void>(
        context: context,
        builder: (ctx) => Dialog(
          backgroundColor: const Color(0xFF0D1117),
          insetPadding: const EdgeInsets.all(8),
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Flexible(
              child: InteractiveViewer(
                  maxScale: 6, child: _image(key, BoxFit.contain)),
            ),
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(_time(key),
                  style: const TextStyle(color: Colors.white54, fontSize: 12)),
            ),
          ]),
        ),
      );

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Wszystkie zdjęcia (${cam.photos.length})',
              style: const TextStyle(color: Colors.white38, fontSize: 11)),
          const SizedBox(height: 6),
          SizedBox(
            height: 96,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: cam.photos.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (ctx, i) {
                final key = cam.photos[i];
                return GestureDetector(
                  onTap: () => _open(ctx, key),
                  child: Column(children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(6),
                      child: SizedBox(
                          width: 128, height: 72, child: _image(key, BoxFit.cover)),
                    ),
                    const SizedBox(height: 4),
                    Text(_time(key),
                        style: const TextStyle(
                            color: Colors.white38, fontSize: 10)),
                  ]),
                );
              },
            ),
          ),
        ],
      );
}

// Harmonogram filmu — balon wykonuje go sam, także bez łączności

class _PlanSection extends StatelessWidget {
  final CameraService cam;
  const _PlanSection({required this.cam});

  @override
  Widget build(BuildContext context) {
    final rp = context.watch<MissionService>().info?.rp;
    final plan = cam.plan;
    final (status, color) = plan == null
        ? ('Domyślnie: nagrywa cały czas', Colors.white38)
        : rp == null
            ? ('Brak potwierdzenia z balonu', Colors.orangeAccent)
            : rp[0] == plan.id
                ? ('Balon potwierdził ✓  •  film teraz: ${rp.length > 1 && rp[1] == 1 ? 'nagrywa' : 'stoi'}',
                    Colors.greenAccent)
                : ('Czeka na potwierdzenie z balonu (balon ma #${rp[0]})', Colors.orangeAccent);
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.03),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Colors.white12),
      ),
      child: Row(children: [
        const Icon(Icons.schedule, color: Colors.white38, size: 18),
        const SizedBox(width: 8),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(plan == null ? 'Harmonogram filmu' : 'Harmonogram filmu #${plan.id}',
                style: const TextStyle(color: Colors.white70, fontSize: 12, fontWeight: FontWeight.bold)),
            if (plan != null)
              Text(plan.summary, style: const TextStyle(color: Colors.white54, fontSize: 11)),
            Text(status, style: TextStyle(color: color, fontSize: 11)),
          ]),
        ),
        TextButton(
          onPressed: () async {
            if (!await requirePin(context)) return;
            if (!context.mounted) return;
            final res = await showDialog<(bool, List<(double, double?)>)>(
                context: context, builder: (_) => _PlanDialog(plan: plan));
            if (res == null || !context.mounted) return;
            final err = await cam.savePlan(res.$1, res.$2);
            if (!context.mounted) return;
            ScaffoldMessenger.of(context).showSnackBar(SnackBar(
              content: Text(err ?? 'Harmonogram wysłany — balon potwierdzi go w beaconie'),
              backgroundColor: err == null ? Colors.green[800] : Colors.red[800],
            ));
          },
          child: const Text('Edytuj'),
        ),
      ]),
    );
  }
}

class _PlanDialog extends StatefulWidget {
  final RecPlan? plan;
  const _PlanDialog({required this.plan});

  @override
  State<_PlanDialog> createState() => _PlanDialogState();
}

class _PlanDialogState extends State<_PlanDialog> {
  late bool _pre;
  final List<(TextEditingController, TextEditingController)> _rows = [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _pre = widget.plan?.pre ?? true;
    for (final (a, b) in widget.plan?.windows ?? const <(double, double?)>[(0.0, null)]) {
      _add(RecPlan.fmt(a), b == null ? '' : RecPlan.fmt(b));
    }
  }

  void _add([String a = '', String b = '']) =>
      _rows.add((TextEditingController(text: a), TextEditingController(text: b)));

  @override
  void dispose() {
    for (final (a, b) in _rows) {
      a.dispose();
      b.dispose();
    }
    super.dispose();
  }

  void _save() {
    final out = <(double, double?)>[];
    for (final (ca, cb) in _rows) {
      final a = double.tryParse(ca.text.replaceAll(',', '.'));
      final bText = cb.text.trim();
      final b = bText.isEmpty ? null : double.tryParse(bText.replaceAll(',', '.'));
      if (a == null || a < 0 || (bText.isNotEmpty && (b == null || b <= a)) || (b ?? 0) > 1440) {
        setState(() => _error = 'Każde okno: „od” ≥ 0, „do” większe od „od” (puste = do końca)');
        return;
      }
      out.add((a, b));
    }
    if (out.length > 10) {
      setState(() => _error = 'Najwyżej 10 okien');
      return;
    }
    Navigator.pop(context, (_pre, out));
  }

  Widget _num(TextEditingController c, String label) => Expanded(
        child: TextField(
          controller: c,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          style: const TextStyle(color: Colors.white),
          decoration: InputDecoration(
            labelText: label,
            isDense: true,
            labelStyle: const TextStyle(color: Colors.white38, fontSize: 12),
          ),
        ),
      );

  @override
  Widget build(BuildContext context) => AlertDialog(
        backgroundColor: const Color(0xFF161B22),
        title: const Text('Harmonogram filmu', style: TextStyle(color: Colors.white)),
        content: SizedBox(
          width: 360,
          child: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                value: _pre,
                onChanged: (v) => setState(() => _pre = v),
                title: const Text('Nagrywaj przed startem', style: TextStyle(color: Colors.white70)),
              ),
              const Text('Okna nagrywania w locie, w minutach od START (T+).\nPuste „do” = do końca lotu.',
                  style: TextStyle(color: Colors.white38, fontSize: 11)),
              const SizedBox(height: 6),
              for (var i = 0; i < _rows.length; i++)
                Row(children: [
                  _num(_rows[i].$1, 'od T+ min'),
                  const SizedBox(width: 10),
                  _num(_rows[i].$2, 'do T+ min'),
                  IconButton(
                    icon: const Icon(Icons.delete_outline, color: Colors.white38, size: 20),
                    onPressed: () => setState(() => _rows.removeAt(i)),
                  ),
                ]),
              if (_rows.length < 10)
                TextButton.icon(
                  onPressed: () => setState(_add),
                  icon: const Icon(Icons.add, size: 18),
                  label: const Text('Dodaj okno'),
                ),
              if (_rows.isEmpty)
                const Text('Bez okien film w locie nie nagrywa się wcale.',
                    style: TextStyle(color: Colors.orangeAccent, fontSize: 11)),
              if (_error != null)
                Text(_error!, style: const TextStyle(color: Colors.redAccent, fontSize: 11)),
            ]),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Anuluj')),
          TextButton(onPressed: _save, child: const Text('Wyślij do balonu')),
        ],
      );
}
