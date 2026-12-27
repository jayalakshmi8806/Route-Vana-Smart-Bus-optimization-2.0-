import 'package:flutter/material.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/services/api_client.dart';
import 'package:routevana_passenger/services/auth_service.dart';
import 'package:routevana_passenger/services/location_service.dart';
import 'package:routevana_passenger/services/offline_travel_service.dart';

class ThemeViewModel extends ChangeNotifier {
  ThemeViewModel({required AuthService authService}) : _authService = authService;

  final AuthService _authService;
  ThemeMode _themeMode = ThemeMode.light;
  ThemeMode get themeMode => _themeMode;
  bool get isDark => _themeMode == ThemeMode.dark;

  Future<void> init() async {
    final dark = await _authService.isDarkTheme();
    _themeMode = dark ? ThemeMode.dark : ThemeMode.light;
    notifyListeners();
  }

  Future<void> toggleTheme(bool dark) async {
    _themeMode = dark ? ThemeMode.dark : ThemeMode.light;
    await _authService.setDarkTheme(dark);
    notifyListeners();
  }
}

class SessionViewModel extends ChangeNotifier {
  SessionViewModel({
    required AuthService authService,
    required ApiClient apiClient,
  })  : _authService = authService,
        _apiClient = apiClient;

  final AuthService _authService;
  final ApiClient _apiClient;

  bool _initialized = false;
  bool _hasOnboarded = false;
  bool _isLoading = false;
  String? _errorMessage;
  String _bearerToken = '';
  PassengerProfile? _profile;

  bool get initialized => _initialized;
  bool get hasOnboarded => _hasOnboarded;
  bool get isAuthenticated => _profile != null;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;
  String get bearerToken => _bearerToken;
  PassengerProfile? get profile => _profile;

  Future<void> bootstrap() async {
    _hasOnboarded = await _authService.hasCompletedOnboarding();
    _profile = await _authService.restoreCachedSession();
    _initialized = true;
    notifyListeners();
  }

  Future<void> completeOnboarding() async {
    await _authService.markOnboardingComplete();
    _hasOnboarded = true;
    notifyListeners();
  }

  Future<bool> signIn({
    required String identifier,
    required String provider,
    String? firebaseIdToken,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      final result = await _authService.signIn(
        identifier: identifier,
        provider: provider,
        firebaseIdToken: firebaseIdToken,
      );
      _profile = result.profile;
      _bearerToken = result.token;
      return true;
    } on ApiException catch (e) {
      _errorMessage = e.message;
      return false;
    } catch (_) {
      _errorMessage = 'Unable to sign in right now. Please try again.';
      return false;
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> updateProfile({
    required String fullName,
    required String preferredLanguage,
    String? accessibilityNeeds,
  }) async {
    final current = _profile;
    if (current == null) return;

    if (current.isBackendSynced && _bearerToken.isNotEmpty) {
      final updatedJson = await _apiClient.updateMyProfile(
        _bearerToken,
        fullName: fullName,
        preferredLanguage: preferredLanguage,
        accessibilityNeeds: accessibilityNeeds,
      );
      _profile = PassengerProfile.fromApiJson(updatedJson).copyWith(
        preferredLanguage: preferredLanguage,
        accessibilityNeeds: accessibilityNeeds,
      );
    } else {
      _profile = current.copyWith(
        fullName: fullName,
        preferredLanguage: preferredLanguage,
        accessibilityNeeds: accessibilityNeeds,
      );
    }
    notifyListeners();
  }

  Future<void> signOut() async {
    await _authService.signOut();
    _profile = null;
    _bearerToken = '';
    _errorMessage = null;
    notifyListeners();
  }
}

class TransitViewModel extends ChangeNotifier {
  TransitViewModel({
    required OfflineTravelService offlineService,
    ApiClient? apiClient,
    LocationService? locationService,
  })  : _offlineService = offlineService,
        _apiClient = apiClient,
        _locationService = locationService;

  final OfflineTravelService _offlineService;
  final ApiClient? _apiClient;
  final LocationService? _locationService;

  String _searchQuery = '';
  bool _evOnly = false;
  bool _isLoading = false;
  String? _errorMessage;
  OfflineTravelSnapshot? _offlineSnapshot;
  DataSourceStatus _dataSourceStatus = DataSourceStatus.previewFallback;
  List<TransitRoute> _routes = OfflineTravelService.sampleRoutes;
  List<BusStopItem> _nearbyStops = OfflineTravelService.sampleStops;
  final Map<String, TransitRoute> _routeDetailsCache = <String, TransitRoute>{};
  final Map<String, List<RouteStopPin>> _routeStopPins = <String, List<RouteStopPin>>{
    'rt-e12': const <RouteStopPin>[
      RouteStopPin(stopCode: 'CS-01', stopName: 'Central Station', latitude: 12.9762, longitude: 77.5713),
      RouteStopPin(stopCode: 'CP-04', stopName: 'Civic Plaza', latitude: 12.9810, longitude: 77.5845),
      RouteStopPin(stopCode: 'BH-07', stopName: 'Botanical Hub', latitude: 12.9784, longitude: 77.5992),
      RouteStopPin(stopCode: 'GT-12', stopName: 'Green Tech Park', latitude: 12.9912, longitude: 77.6320),
    ],
    'rt-c04': const <RouteStopPin>[
      RouteStopPin(stopCode: 'HT-01', stopName: 'Harbor Terminal', latitude: 12.9620, longitude: 77.5580),
      RouteStopPin(stopCode: 'MS-03', stopName: 'Market Square', latitude: 12.9690, longitude: 77.5720),
      RouteStopPin(stopCode: 'MH-06', stopName: 'Metro Hospital', latitude: 12.9735, longitude: 77.5880),
    ],
  };
  List<LiveVehicleTelemetry> _liveVehicles = const <LiveVehicleTelemetry>[
    LiveVehicleTelemetry(
      vehicleId: 'preview-ev-104',
      busCode: 'BUS-EV-104',
      routeId: 'rt-e12',
      routeCode: 'EV-12',
      isEv: true,
      latitude: 12.9798,
      longitude: 77.5810,
      speedKmh: 32.0,
      nextStopName: 'Civic Plaza',
      routeProgressPct: 33.3,
      estimatedEtaMinutes: 4.5,
      occupancyLevel: 'MODERATE',
      capacity: 45,
      isSimulated: true,
      dataSource: 'preview_fallback',
      lastUpdatedLabel: 'Preview',
    ),
  ];
  bool _trackingFromBackend = false;
  PassengerPosition? _passengerPosition;
  String? _locationNotice;
  ArrivalPredictionItem? _arrivalPrediction;
  List<TrafficSegmentItem> _trafficSegments = const <TrafficSegmentItem>[];
  bool _predictionsFromBackend = false;
  List<OptimizedRouteOption> _optimizedRecommendations = const <OptimizedRouteOption>[];
  String _optimizationPriority = 'balanced';
  String? _optimizationDisclosure;
  CarbonEstimateReport? _carbonReport;
  bool _carbonFromBackend = false;

  final List<AppNotificationItem> _notifications = <AppNotificationItem>[
    const AppNotificationItem(
      id: 'n-1',
      category: 'SERVICE_ALERT',
      title: 'EV-12 Express Running Smoothly',
      body: 'Electric fleet priority active on Central Station — Tech Park corridor (Preview notice).',
      timeLabel: '5m ago',
    ),
    const AppNotificationItem(
      id: 'n-2',
      category: 'ECO_POINTS',
      title: 'Journey Verification Policy',
      body: 'Eco-Points are awarded only after verified transit journeys, never simply for opening the app.',
      timeLabel: '1h ago',
    ),
  ];

  String get searchQuery => _searchQuery;
  bool get evOnly => _evOnly;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;
  OfflineTravelSnapshot? get offlineSnapshot => _offlineSnapshot;
  DataSourceStatus get dataSourceStatus => _dataSourceStatus;
  List<AppNotificationItem> get notifications => List<AppNotificationItem>.unmodifiable(_notifications);
  List<BusStopItem> get nearbyStops => List<BusStopItem>.unmodifiable(_nearbyStops);
  List<TransitRoute> get allRoutes => List<TransitRoute>.unmodifiable(_routes);
  List<LiveVehicleTelemetry> get liveVehicles => List<LiveVehicleTelemetry>.unmodifiable(_liveVehicles);
  bool get trackingFromBackend => _trackingFromBackend;
  PassengerPosition? get passengerPosition => _passengerPosition;
  String? get locationNotice => _locationNotice;
  ArrivalPredictionItem? get arrivalPrediction => _arrivalPrediction;
  List<TrafficSegmentItem> get trafficSegments => List<TrafficSegmentItem>.unmodifiable(_trafficSegments);
  bool get predictionsFromBackend => _predictionsFromBackend;
  List<OptimizedRouteOption> get optimizedRecommendations =>
      List<OptimizedRouteOption>.unmodifiable(_optimizedRecommendations);
  String get optimizationPriority => _optimizationPriority;
  String? get optimizationDisclosure => _optimizationDisclosure;
  CarbonEstimateReport? get carbonReport => _carbonReport;
  bool get carbonFromBackend => _carbonFromBackend;

  List<RouteStopPin> stopPinsForRoute(String routeId) =>
      _routeStopPins[routeId] ?? const <RouteStopPin>[];

  List<TransitRoute> get filteredRoutes {
    final q = _searchQuery.trim().toLowerCase();
    return _routes.where((route) {
      if (_evOnly && !route.isEvPreferred) return false;
      if (q.isEmpty) return true;
      return route.name.toLowerCase().contains(q) ||
          route.routeCode.toLowerCase().contains(q) ||
          route.origin.toLowerCase().contains(q) ||
          route.destination.toLowerCase().contains(q);
    }).toList();
  }

  TransitRoute? findRouteById(String routeId) {
    final cachedDetail = _routeDetailsCache[routeId];
    if (cachedDetail != null) return cachedDetail;
    for (final route in _routes) {
      if (route.id == routeId) return route;
    }
    return null;
  }

  void setSearchQuery(String query) {
    _searchQuery = query;
    notifyListeners();
  }

  void setEvOnly(bool value) {
    _evOnly = value;
    notifyListeners();
  }

  void markNotificationRead(String id) {
    final index = _notifications.indexWhere((n) => n.id == id);
    if (index == -1) return;
    _notifications[index] = _notifications[index].copyWith(isRead: true);
    notifyListeners();
  }

  /// Syncs routes and nearby stops from `/api/v1`, caching offline on success
  /// and falling back gracefully to persisted offline data or preview records.
  Future<void> syncTransitCatalog({
    double lat = 12.9762,
    double lng = 77.5713,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final client = _apiClient;
      if (client != null) {
        final rawRoutes = await client.fetchRoutes();
        final rawStops = await client.fetchNearbyStops(lat: lat, lng: lng, radiusM: 5000);
        final parsedRoutes = rawRoutes.map((j) => TransitRoute.fromApiJson(j)).toList();
        final parsedStops = rawStops.map((j) => BusStopItem.fromApiJson(j)).toList();

        if (parsedRoutes.isNotEmpty) _routes = parsedRoutes;
        if (parsedStops.isNotEmpty) _nearbyStops = parsedStops;

        await _offlineService.cacheTransitData(routes: _routes, stops: _nearbyStops);
        _dataSourceStatus = DataSourceStatus.backendSynced;
        return;
      }
    } catch (_) {
      // Fall through to cached offline store if network/backend is unreachable.
    } finally {
      _isLoading = false;
    }

    final cachedRoutes = await _offlineService.loadCachedRoutes();
    final cachedStops = await _offlineService.loadCachedStops();
    if (cachedRoutes != null || cachedStops != null) {
      if (cachedRoutes != null && cachedRoutes.isNotEmpty) _routes = cachedRoutes;
      if (cachedStops != null && cachedStops.isNotEmpty) _nearbyStops = cachedStops;
      _dataSourceStatus = DataSourceStatus.offlineCached;
    } else {
      _routes = OfflineTravelService.sampleRoutes;
      _nearbyStops = OfflineTravelService.sampleStops;
      _dataSourceStatus = DataSourceStatus.previewFallback;
    }
    notifyListeners();
  }

  Future<void> loadRouteDetail(String routeId) async {
    final client = _apiClient;
    if (client == null) return;
    try {
      final json = await client.fetchRouteDetail(routeId);
      _routeDetailsCache[routeId] = TransitRoute.fromApiJson(json);
      final rawStops = json['stops'];
      if (rawStops is List) {
        _routeStopPins[routeId] = rawStops
            .whereType<Map<String, dynamic>>()
            .map((s) => RouteStopPin.fromApiJson(s))
            .toList();
      }
      notifyListeners();
    } catch (_) {
      // Retain summary route data if detail request fails offline.
    }
  }

  Future<void> loadLiveTrackingForRoute(String routeId) async {
    await loadRouteDetail(routeId);
    final client = _apiClient;
    if (client == null) return;
    try {
      final json = await client.fetchRouteLiveVehicles(routeId);
      final rawList = json['active_vehicles'];
      if (rawList is List) {
        _liveVehicles = rawList
            .whereType<Map<String, dynamic>>()
            .map((v) => LiveVehicleTelemetry.fromApiJson(v))
            .toList();
        _trackingFromBackend = true;
        notifyListeners();
      }
    } catch (_) {
      _trackingFromBackend = false;
      notifyListeners();
    }
  }

  Future<void> requestPassengerLocation() async {
    final svc = _locationService;
    if (svc == null) {
      _locationNotice = 'Location service unavailable in this test environment.';
      notifyListeners();
      return;
    }
    final res = await svc.requestCurrentPosition();
    _passengerPosition = res.position;
    _locationNotice = res.granted
        ? 'Showing your device location on map.'
        : (res.message ?? 'Location permission declined.');
    notifyListeners();
    if (res.position != null) {
      await syncTransitCatalog(
        lat: res.position!.latitude,
        lng: res.position!.longitude,
      );
    }
  }

  Future<void> loadPredictionsAndTraffic() async {
    final client = _apiClient;
    if (client == null) return;
    try {
      final rawTraffic = await client.fetchTrafficSegments();
      _trafficSegments = rawTraffic.map((j) => TrafficSegmentItem.fromApiJson(j)).toList();

      if (_routes.isNotEmpty && _nearbyStops.isNotEmpty) {
        final rawPred = await client.fetchArrivalPrediction(
          routeId: _routes.first.id,
          stopId: _nearbyStops.first.id,
        );
        _arrivalPrediction = ArrivalPredictionItem.fromApiJson(rawPred);
      }
      _predictionsFromBackend = true;
      notifyListeners();
    } catch (_) {
      _predictionsFromBackend = false;
      notifyListeners();
    }
  }

  Future<void> recommendOptimalRoutes({
    required String originStopId,
    required String destinationStopId,
    String priority = 'balanced',
  }) async {
    _optimizationPriority = priority;
    final client = _apiClient;
    if (client == null) return;
    try {
      final json = await client.recommendRoutes(
        originStopId: originStopId,
        destinationStopId: destinationStopId,
        priority: priority,
      );
      final raw = json['recommendations'];
      if (raw is List) {
        _optimizedRecommendations = raw
            .whereType<Map<String, dynamic>>()
            .map((r) => OptimizedRouteOption.fromApiJson(r))
            .toList();
      }
      _optimizationDisclosure = json['emission_disclosure']?.toString();
      notifyListeners();
    } catch (_) {
      _optimizedRecommendations = const <OptimizedRouteOption>[];
      notifyListeners();
    }
  }

  Future<void> loadCarbonEstimate({
    double distanceKm = 14.2,
    String selectedMode = 'electric_bus',
  }) async {
    final client = _apiClient;
    if (client == null) return;
    try {
      final json = await client.estimateEmissions(
        distanceKm: distanceKm,
        selectedMode: selectedMode,
      );
      _carbonReport = CarbonEstimateReport.fromApiJson(json);
      _carbonFromBackend = true;
      notifyListeners();
    } catch (_) {
      _carbonFromBackend = false;
      notifyListeners();
    }
  }

  Future<void> loadOfflinePack(List<DigitalTicket> tickets) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();
    try {
      _offlineSnapshot = await _offlineService.loadOfflineSnapshot(tickets);
    } catch (_) {
      _errorMessage = 'Failed to load cached offline travel information.';
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }

  Future<void> refreshOfflineSync(List<DigitalTicket> tickets) async {
    await syncTransitCatalog();
    await _offlineService.refreshSyncTimestamp();
    await loadOfflinePack(tickets);
  }
}

class TicketingViewModel extends ChangeNotifier {
  TicketingViewModel({ApiClient? apiClient}) : _apiClient = apiClient;

  final ApiClient? _apiClient;
  bool _isSubmitting = false;
  bool _syncedWithBackend = false;

  final List<DigitalTicket> _tickets = <DigitalTicket>[
    const DigitalTicket(
      id: 'tkt-sample-1',
      ticketCode: 'RV-SANDBOX-2026-001',
      routeCode: 'EV-12',
      routeName: 'Central Station — Tech Park Express',
      originStop: 'Central Station',
      destinationStop: 'Green Tech Park',
      fareAmount: 1.75,
      status: 'ACTIVE',
      expiresAtLabel: 'Valid today (Sandbox Preview)',
      isSandbox: true,
    ),
  ];

  final List<PaymentRecord> _payments = <PaymentRecord>[
    const PaymentRecord(
      id: 'pay-sample-1',
      reference: 'SBX-PAY-90412',
      amount: 1.75,
      status: 'SUCCEEDED',
      refundStatus: 'NONE',
      dateLabel: 'Today, 08:15',
      isSandbox: true,
    ),
  ];

  int _ecoPointsBalance = 140;
  final List<String> _redeemedRewards = <String>[];
  List<Map<String, dynamic>> _rewardCatalogue = <Map<String, dynamic>>[
    <String, dynamic>{
      'id': 'rwd-sample-1',
      'title': 'Free Single Bus Ride Pass',
      'partner_name': 'RouteVana Transit',
      'points_cost': 100,
    },
    <String, dynamic>{
      'id': 'rwd-sample-2',
      'title': 'Green Coffee Voucher',
      'partner_name': 'EcoCafe Partner',
      'points_cost': 180,
    },
  ];
  bool _rewardsFromBackend = false;

  bool get isSubmitting => _isSubmitting;
  bool get syncedWithBackend => _syncedWithBackend;
  List<DigitalTicket> get tickets => List<DigitalTicket>.unmodifiable(_tickets);
  List<PaymentRecord> get payments => List<PaymentRecord>.unmodifiable(_payments);
  int get ecoPointsBalance => _ecoPointsBalance;
  List<String> get redeemedRewards => List<String>.unmodifiable(_redeemedRewards);
  List<Map<String, dynamic>> get rewardCatalogue => List<Map<String, dynamic>>.unmodifiable(_rewardCatalogue);
  bool get rewardsFromBackend => _rewardsFromBackend;

  Future<DigitalTicket> purchaseTicket({
    required TransitRoute route,
    required String originStop,
    required String destinationStop,
    String? originStopId,
    String? destinationStopId,
    String bearerToken = '',
  }) async {
    _isSubmitting = true;
    notifyListeners();
    try {
      final client = _apiClient;
      if (client != null &&
          bearerToken.isNotEmpty &&
          originStopId != null &&
          destinationStopId != null) {
        final payJson = await client.checkoutPaymentSandbox(
          bearerToken,
          routeId: route.id,
          originStopId: originStopId,
          destinationStopId: destinationStopId,
        );
        final payment = PaymentRecord.fromApiJson(payJson);
        final tktJson = await client.issueQrTicket(
          bearerToken,
          paymentId: payment.id,
          routeId: route.id,
          originStopId: originStopId,
          destinationStopId: destinationStopId,
        );
        final ticket = DigitalTicket.fromApiJson(
          tktJson,
          routeCode: route.routeCode,
          routeName: route.name,
          originStop: originStop,
          destinationStop: destinationStop,
        );
        _payments.insert(0, payment);
        _tickets.insert(0, ticket);
        _syncedWithBackend = true;
        return ticket;
      }
    } catch (_) {
      // Fall back cleanly to local sandbox ticket preview when offline/unauthenticated.
    } finally {
      _isSubmitting = false;
      notifyListeners();
    }

    return bookSandboxTicket(
      route: route,
      originStop: originStop,
      destinationStop: destinationStop,
    );
  }

  Future<void> syncPaymentsFromBackend(String bearerToken) async {
    final client = _apiClient;
    if (client == null || bearerToken.isEmpty) return;
    try {
      final raw = await client.fetchMyPayments(bearerToken);
      if (raw.isNotEmpty) {
        _payments
          ..clear()
          ..addAll(raw.map((j) => PaymentRecord.fromApiJson(j)));
        _syncedWithBackend = true;
        notifyListeners();
      }
    } catch (_) {
      // Retain existing payment list on offline failure.
    }
  }

  DigitalTicket bookSandboxTicket({
    required TransitRoute route,
    required String originStop,
    required String destinationStop,
  }) {
    final suffix = (_tickets.length + 1).toString().padLeft(3, '0');
    final ticket = DigitalTicket(
      id: 'tkt-sbx-$suffix',
      ticketCode: 'RV-SANDBOX-2026-$suffix',
      routeCode: route.routeCode,
      routeName: route.name,
      originStop: originStop,
      destinationStop: destinationStop,
      fareAmount: route.baseFare,
      status: 'ACTIVE',
      expiresAtLabel: 'Valid 4 hours (Sandbox Preview)',
      isSandbox: true,
    );
    _tickets.insert(0, ticket);
    _payments.insert(
      0,
      PaymentRecord(
        id: 'pay-sbx-$suffix',
        reference: 'SBX-PAY-90$suffix',
        amount: route.baseFare,
        status: 'SUCCEEDED',
        refundStatus: 'NONE',
        dateLabel: 'Just now',
        isSandbox: true,
      ),
    );
    notifyListeners();
    return ticket;
  }

  bool redeemReward({required String title, required int cost}) {
    if (_ecoPointsBalance < cost) return false;
    _ecoPointsBalance -= cost;
    _redeemedRewards.insert(0, '$title (-$cost pts)');
    notifyListeners();
    return true;
  }

  Future<void> syncRewardsFromBackend(String bearerToken) async {
    final client = _apiClient;
    if (client == null) return;
    try {
      final cat = await client.fetchRewardCatalogue();
      if (cat.isNotEmpty) {
        _rewardCatalogue = cat;
      }
      if (bearerToken.isNotEmpty) {
        final bal = await client.fetchEcoBalance(bearerToken);
        _ecoPointsBalance = (bal['balance'] as num?)?.toInt() ?? _ecoPointsBalance;
        _rewardsFromBackend = true;
      }
      notifyListeners();
    } catch (_) {
      // Retain existing preview rewards when offline.
    }
  }

  Future<bool> redeemCatalogReward({
    required String rewardId,
    required String title,
    required int cost,
    String bearerToken = '',
  }) async {
    final client = _apiClient;
    if (client != null && bearerToken.isNotEmpty) {
      try {
        final res = await client.redeemEcoReward(bearerToken, rewardId: rewardId);
        _ecoPointsBalance = (res['new_balance'] as num?)?.toInt() ?? (_ecoPointsBalance - cost);
        final voucher = res['voucher_code']?.toString() ?? 'ISSUED';
        _redeemedRewards.insert(0, '$title ($voucher • -$cost pts)');
        _rewardsFromBackend = true;
        notifyListeners();
        return true;
      } catch (_) {
        return false;
      }
    }
    return redeemReward(title: title, cost: cost);
  }
}
