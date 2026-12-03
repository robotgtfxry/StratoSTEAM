import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'settings_service.dart';

/// Harmonogram filmu: okna w minutach od startu (T+); do == null → do końca lotu.
class RecPlan {
  final int id;
  final bool pre; // nagrywać przed startem
  final List<(double, double?)> windows;
  const RecPlan(this.id, this.pre, this.windows);

  static RecPlan? fromJson(Map<String, dynamic>? j) {
    if (j == null) return null;
    return RecPlan(
      (j['id'] as num).toInt(),
      j['pre'] == true,
      [
        for (final w in (j['w'] as List))
          ((w[0] as num).toDouble(), (w[1] as num?)?.toDouble())
      ],
    );
  }

  static String fmt(double m) =>
      m == m.roundToDouble() ? m.toInt().toString() : m.toStringAsFixed(1);

  String get summary {
    final parts = [
      for (final (a, b) in windows)
        b == null ? 'od T+${fmt(a)} min do końca' : 'T+${fmt(a)}–${fmt(b)} min'
    ];
    return '${pre ? 'nagrywa' : 'nie nagrywa'} przed startem; w locie: '
        '${parts.isEmpty ? 'wcale' : parts.join(', ')}';
  }
}

class CameraService extends ChangeNotifier {
  final SettingsService _settings;

  bool recording = true;   // kamera startuje z nagrywaniem
  bool photoLoading = false;
  bool? lastPhotoOk;
  String? lastPhotoError;   // dlaczego się nie udało (np. zły klucz API)
  bool recLoading = false;

  Uint8List? latestPhoto;
  DateTime? latestPhotoTs;
  int _latestId = -1;

  /// Harmonogram filmu zapisany na serwerze (balon potwierdza numer w beaconie).
  RecPlan? plan;

  /// Wysyła nowy harmonogram. Zwraca komunikat błędu albo null.
  Future<String?> savePlan(bool pre, List<(double, double?)> windows) async {
    try {
      final r = await http
          .post(
            Uri.parse('${_settings.serverUrl}/api/camera/plan'),
            headers: _headers,
            body: jsonEncode({
              'pre': pre,
              'w': [for (final (a, b) in windows) [a, b]],
            }),
          )
          .timeout(const Duration(seconds: 5));
      if (r.statusCode != 202) {
        try {
          return '${jsonDecode(utf8.decode(r.bodyBytes))['detail']}';
        } catch (_) {
          return 'Serwer odpowiedział ${r.statusCode}';
        }
      }
      plan = RecPlan.fromJson(jsonDecode(r.body)['plan'] as Map<String, dynamic>);
      notifyListeners();
      return null;
    } catch (_) {
      return 'Brak połączenia z serwerem';
    }
  }

  Future<void> _fetchPlan() async {
    try {
      final r = await http
          .get(Uri.parse('${_settings.serverUrl}/api/camera/plan'), headers: photoHeaders)
          .timeout(const Duration(seconds: 5));
      if (r.statusCode == 200) {
        final p = RecPlan.fromJson(jsonDecode(r.body)['plan'] as Map<String, dynamic>?);
        if (p?.id != plan?.id) {
          plan = p;
          notifyListeners();
        }
      }
    } catch (_) {}
  }

  /// Zapisane zdjęcia, od najnowszego (klucz = czas zdjęcia w sekundach).
  List<int> photos = [];

  String photoUrl(int key) => '${_settings.serverUrl}/api/camera/photos/$key';
  Map<String, String> get photoHeaders => {'X-API-Key': _settings.apiKey};

  // Disk usage
  double? diskUsedGb;
  double? diskFreeGb;
  double? diskTotalGb;
  double? diskUsedPct;

  Timer? _pollTimer;
  Timer? _storagePollTimer;

  CameraService(this._settings) {
    _pollTimer = Timer.periodic(const Duration(seconds: 3), (_) => _fetchLatest());
    _storagePollTimer = Timer.periodic(const Duration(seconds: 10), (_) {
      _fetchStorage();
      _fetchPhotos();
      _fetchPlan();
    });
    _fetchPhotos();
    _fetchPlan();
  }

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'X-API-Key': _settings.apiKey,
      };

  /// Wyślij żądanie zdjęcia do backendu.
  /// cam: 0 = kamera RPi, 1 = ESP32-CAM (słabsza jakość)
  Future<void> requestPhoto({int cam = 0}) async {
    photoLoading = true;
    lastPhotoOk = null;
    lastPhotoError = null;
    notifyListeners();
    try {
      final r = await http
          .post(
            Uri.parse('${_settings.serverUrl}/api/camera/photo?cam=$cam'),
            headers: _headers,
          )
          .timeout(const Duration(seconds: 5));
      lastPhotoOk = r.statusCode == 202;
      lastPhotoError = switch (r.statusCode) {
        202 => null,
        401 || 422 => 'Zły klucz API — wpisz go w Ustawieniach',
        404 => 'Serwer nie zna tej funkcji — zły adres serwera?',
        _ => 'Serwer odpowiedział ${r.statusCode}',
      };
    } catch (_) {
      lastPhotoOk = false;
      lastPhotoError = 'Brak połączenia z serwerem — sprawdź adres i internet';
    } finally {
      photoLoading = false;
      notifyListeners();
    }
  }

  /// Włącz / wyłącz nagrywanie.
  Future<void> setRecording(bool on) async {
    recLoading = true;
    notifyListeners();
    try {
      await http
          .post(
            Uri.parse('${_settings.serverUrl}/api/camera/record'),
            headers: _headers,
            body: jsonEncode({'on': on}),
          )
          .timeout(const Duration(seconds: 5));
      recording = on;
    } catch (_) {}
    recLoading = false;
    notifyListeners();
  }

  Future<void> _fetchStorage() async {
    try {
      final r = await http
          .get(
            Uri.parse('${_settings.serverUrl}/api/camera/storage'),
            headers: {'X-API-Key': _settings.apiKey},
          )
          .timeout(const Duration(seconds: 3));
      if (r.statusCode == 200) {
        final d = jsonDecode(r.body) as Map<String, dynamic>;
        diskUsedGb  = (d['used_gb']  as num).toDouble();
        diskFreeGb  = (d['free_gb']  as num).toDouble();
        diskTotalGb = (d['total_gb'] as num).toDouble();
        diskUsedPct = (d['used_pct'] as num).toDouble();
        notifyListeners();
      }
    } catch (_) {}
  }

  Future<void> _fetchPhotos() async {
    try {
      final r = await http
          .get(
            Uri.parse('${_settings.serverUrl}/api/camera/photos?limit=60'),
            headers: photoHeaders,
          )
          .timeout(const Duration(seconds: 5));
      if (r.statusCode == 200) {
        final list = [
          for (final p in (jsonDecode(r.body)['photos'] as List))
            p['key'] as int
        ];
        if (!listEquals(list, photos)) {
          photos = list;
          notifyListeners();
        }
      }
    } catch (_) {}
  }

  Future<void> _fetchLatest() async {
    try {
      final r = await http
          .get(
            Uri.parse('${_settings.serverUrl}/api/camera/latest'),
            headers: {'X-API-Key': _settings.apiKey},
          )
          .timeout(const Duration(seconds: 3));
      if (r.statusCode == 200) {
        final data = jsonDecode(r.body) as Map<String, dynamic>;
        final newId = data['id'] as int;
        if (newId != _latestId) {
          _latestId = newId;
          latestPhoto = base64Decode(data['b64'] as String);
          latestPhotoTs = DateTime.fromMillisecondsSinceEpoch(
              ((data['ts'] as num) * 1000).toInt());
          notifyListeners();
        }
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _storagePollTimer?.cancel();
    super.dispose();
  }
}
