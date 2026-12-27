import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/config/app_config.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';
import 'package:routevana_passenger/services/api_client.dart';
import 'package:routevana_passenger/services/auth_service.dart';
import 'package:routevana_passenger/services/local_cache_service.dart';
import 'package:routevana_passenger/services/location_service.dart';
import 'package:routevana_passenger/services/offline_travel_service.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(RouteVanaPassengerApp(store: SharedPrefsStore()));
}

class RouteVanaPassengerApp extends StatefulWidget {
  const RouteVanaPassengerApp({
    super.key,
    required this.store,
    this.apiClient,
    this.locationService,
  });

  final KeyValueStore store;
  final ApiClient? apiClient;
  final LocationService? locationService;

  @override
  State<RouteVanaPassengerApp> createState() => _RouteVanaPassengerAppState();
}

class _RouteVanaPassengerAppState extends State<RouteVanaPassengerApp> {
  late final ApiClient _apiClient;
  late final AuthService _authService;
  late final OfflineTravelService _offlineService;
  late final ThemeViewModel _themeViewModel;
  late final SessionViewModel _sessionViewModel;
  late final TransitViewModel _transitViewModel;
  late final TicketingViewModel _ticketingViewModel;
  late final GoRouter _router;

  @override
  void initState() {
    super.initState();
    _apiClient = widget.apiClient ?? ApiClient();
    _authService = AuthService(apiClient: _apiClient, store: widget.store);
    _offlineService = OfflineTravelService(store: widget.store);
    _themeViewModel = ThemeViewModel(authService: _authService)..init();
    _sessionViewModel = SessionViewModel(
      authService: _authService,
      apiClient: _apiClient,
    )..bootstrap();
    _transitViewModel = TransitViewModel(
      offlineService: _offlineService,
      apiClient: _apiClient,
      locationService: widget.locationService ?? GeolocatorLocationService(),
    );
    _ticketingViewModel = TicketingViewModel(apiClient: _apiClient);
    _router = createAppRouter(_sessionViewModel);
  }

  @override
  void dispose() {
    _router.dispose();
    _themeViewModel.dispose();
    _sessionViewModel.dispose();
    _transitViewModel.dispose();
    _ticketingViewModel.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider<ThemeViewModel>.value(value: _themeViewModel),
        ChangeNotifierProvider<SessionViewModel>.value(value: _sessionViewModel),
        ChangeNotifierProvider<TransitViewModel>.value(value: _transitViewModel),
        ChangeNotifierProvider<TicketingViewModel>.value(value: _ticketingViewModel),
      ],
      child: Consumer<ThemeViewModel>(
        builder: (context, themeVm, _) {
          return MaterialApp.router(
            title: AppConfig.appName,
            debugShowCheckedModeBanner: false,
            theme: RouteVanaTheme.light(),
            darkTheme: RouteVanaTheme.dark(),
            themeMode: themeVm.themeMode,
            routerConfig: _router,
          );
        },
      ),
    );
  }
}
