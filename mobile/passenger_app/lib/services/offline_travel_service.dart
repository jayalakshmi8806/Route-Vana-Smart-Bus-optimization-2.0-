import 'dart:convert';

import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/services/local_cache_service.dart';

/// Persists fetched `/api/v1` transit catalogs offline and exposes preview fallback data.
class OfflineTravelService {
  OfflineTravelService({required KeyValueStore store}) : _store = store;

  static const String _keyLastSyncIso = 'rv_offline_last_sync_iso';
  static const String _keyCachedRoutesJson = 'rv_cached_routes_json';
  static const String _keyCachedStopsJson = 'rv_cached_stops_json';
  final KeyValueStore _store;

  static const List<TransitRoute> sampleRoutes = <TransitRoute>[
    TransitRoute(
      id: 'rt-e12',
      routeCode: 'EV-12',
      name: 'Central Station — Tech Park Express',
      origin: 'Central Station',
      destination: 'Green Tech Park',
      distanceKm: 14.2,
      durationMin: 28,
      baseFare: 1.75,
      isEvPreferred: true,
      stops: <String>[
        'Central Station',
        'Civic Plaza',
        'Botanical Hub',
        'University Gate',
        'Green Tech Park',
      ],
      scheduleTimes: <String>['07:00', '07:15', '07:30', '07:45', '08:00'],
    ),
    TransitRoute(
      id: 'rt-c04',
      routeCode: 'R-04',
      name: 'Harbor Terminal — Metro Hospital',
      origin: 'Harbor Terminal',
      destination: 'Metro Hospital',
      distanceKm: 9.6,
      durationMin: 22,
      baseFare: 1.50,
      isEvPreferred: false,
      stops: <String>[
        'Harbor Terminal',
        'Market Square',
        'Library Crossing',
        'Metro Hospital',
      ],
      scheduleTimes: <String>['07:10', '07:30', '07:50', '08:10'],
    ),
    TransitRoute(
      id: 'rt-e22',
      routeCode: 'EV-22',
      name: 'Airport Link — Eco Corridor',
      origin: 'North Airport',
      destination: 'Central Station',
      distanceKm: 21.5,
      durationMin: 36,
      baseFare: 2.50,
      isEvPreferred: true,
      stops: <String>[
        'North Airport',
        'Solar Depot',
        'Riverfront Park',
        'Central Station',
      ],
      scheduleTimes: <String>['06:45', '07:15', '07:45', '08:15'],
    ),
  ];

  static const List<BusStopItem> sampleStops = <BusStopItem>[
    BusStopItem(
      id: 'st-101',
      stopCode: 'CS-01',
      name: 'Central Station Bay A',
      distanceMeters: 180,
      wheelchairAccessible: true,
      nextArrivals: <String>['EV-12 in 4 min (Preview)', 'EV-22 in 11 min (Preview)'],
    ),
    BusStopItem(
      id: 'st-102',
      stopCode: 'CP-04',
      name: 'Civic Plaza North',
      distanceMeters: 420,
      wheelchairAccessible: true,
      nextArrivals: <String>['EV-12 in 8 min (Preview)', 'R-04 in 14 min (Preview)'],
    ),
    BusStopItem(
      id: 'st-103',
      stopCode: 'BH-07',
      name: 'Botanical Hub',
      distanceMeters: 760,
      wheelchairAccessible: false,
      nextArrivals: <String>['EV-12 in 13 min (Preview)'],
    ),
  ];

  Future<String> cacheTransitData({
    required List<TransitRoute> routes,
    required List<BusStopItem> stops,
  }) async {
    final nowIso = DateTime.now().toUtc().toIso8601String();
    await _store.setString(
      _keyCachedRoutesJson,
      jsonEncode(routes.map((r) => r.toJson()).toList()),
    );
    await _store.setString(
      _keyCachedStopsJson,
      jsonEncode(stops.map((s) => s.toJson()).toList()),
    );
    await _store.setString(_keyLastSyncIso, nowIso);
    return nowIso;
  }

  Future<List<TransitRoute>?> loadCachedRoutes() async {
    final raw = await _store.getString(_keyCachedRoutesJson);
    if (raw == null || raw.isEmpty) return null;
    final decoded = jsonDecode(raw);
    if (decoded is! List) return null;
    return decoded
        .whereType<Map<String, dynamic>>()
        .map((m) => TransitRoute.fromApiJson(m, isSampleData: false))
        .toList();
  }

  Future<List<BusStopItem>?> loadCachedStops() async {
    final raw = await _store.getString(_keyCachedStopsJson);
    if (raw == null || raw.isEmpty) return null;
    final decoded = jsonDecode(raw);
    if (decoded is! List) return null;
    return decoded
        .whereType<Map<String, dynamic>>()
        .map((m) => BusStopItem.fromApiJson(m, isSampleData: false))
        .toList();
  }

  Future<OfflineTravelSnapshot> loadOfflineSnapshot(
    List<DigitalTicket> tickets,
  ) async {
    var lastSync = await _store.getString(_keyLastSyncIso);
    if (lastSync == null) {
      lastSync = DateTime.now().toUtc().toIso8601String();
      await _store.setString(_keyLastSyncIso, lastSync);
    }

    final cachedRoutes = await loadCachedRoutes();
    final cachedStops = await loadCachedStops();

    return OfflineTravelSnapshot(
      savedRoutes: cachedRoutes ?? sampleRoutes,
      savedStops: cachedStops ?? sampleStops,
      savedTickets: tickets,
      travelInstructions: const <String>[
        'Board at the front door and present your QR ticket to the driver validator.',
        'Live bus GPS and LSTM ETA predictions require an active internet connection.',
        'Offline mode shows your last-synced stops, schedules, and purchased tickets.',
      ],
      lastUpdatedIso: lastSync,
    );
  }

  Future<String> refreshSyncTimestamp() async {
    final nowIso = DateTime.now().toUtc().toIso8601String();
    await _store.setString(_keyLastSyncIso, nowIso);
    return nowIso;
  }
}
