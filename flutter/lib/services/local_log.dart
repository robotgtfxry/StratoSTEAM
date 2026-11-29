import 'dart:async';
import 'dart:io';
import 'package:path_provider/path_provider.dart';

/// Zapis każdego pakietu telemetrii w pamięci telefonu — jeden plik CSV na dzień.
/// Katalog: Android/data/<aplikacja>/files/logi (widać go po podłączeniu telefonu kablem).
class LocalLog {
  static const columns = [
    'czas_telefonu', 'seq', 'ts', 'lat', 'lon', 'alt', 'speed_kmh', 'satellites', 'gps_fix',
    'bme_temp', 'bme_hum', 'bme_pres', 'ms_pres', 'ms_alt', 'roll', 'pitch', 'yaw',
    'voltage', 'current_ma', 'rssi', 'snr',
  ];

  static Directory? _dir;
  static Future<void> _queue = Future.value();

  static Future<Directory> dir() async {
    if (_dir != null) return _dir!;
    Directory base;
    try {
      base = await getExternalStorageDirectory() ?? await getApplicationDocumentsDirectory();
    } catch (_) {
      base = await getApplicationDocumentsDirectory();
    }
    final d = Directory('${base.path}/logi');
    await d.create(recursive: true);
    return _dir = d;
  }

  static String _two(int v) => v.toString().padLeft(2, '0');

  static String _cell(dynamic v) {
    if (v == null) return '';
    final s = v.toString();
    return s.contains(',') || s.contains('"') ? '"${s.replaceAll('"', '""')}"' : s;
  }

  /// Dopisuje pakiet (surowy JSON z serwera). Zapisy idą po kolei, błąd nie przerywa aplikacji.
  static void add(Map<String, dynamic> j) {
    _queue = _queue.then((_) async {
      try {
        final now = DateTime.now();
        final day = '${now.year}-${_two(now.month)}-${_two(now.day)}';
        final f = File('${(await dir()).path}/telemetria_$day.csv');
        final fresh = !await f.exists();
        final row = [
          '$day ${_two(now.hour)}:${_two(now.minute)}:${_two(now.second)}',
          for (final c in columns.skip(1)) _cell(j[c]),
        ].join(',');
        await f.writeAsString('${fresh ? '${columns.join(',')}\n' : ''}$row\n',
            mode: FileMode.append, flush: true);
      } catch (_) {}
    });
  }

  /// Pliki logów, od najnowszego.
  static Future<List<File>> files() async {
    try {
      final list = (await dir()).listSync().whereType<File>().where((f) => f.path.endsWith('.csv')).toList()
        ..sort((a, b) => b.path.compareTo(a.path));
      return list;
    } catch (_) {
      return [];
    }
  }
}
