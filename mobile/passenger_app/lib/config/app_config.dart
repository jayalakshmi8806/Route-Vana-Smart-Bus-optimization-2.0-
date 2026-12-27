/// Runtime configuration loaded via `--dart-define` environment flags.
/// Never hardcode API keys or secrets in source files.
class AppConfig {
  const AppConfig._();

  static const String appName = 'RouteVana';
  static const String tagline = 'Move Smarter. Move Greener.';

  static const String apiBaseUrl = String.fromEnvironment(
    'ROUTEVANA_API_BASE_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1',
  );

  static const String googleMapsApiKey = String.fromEnvironment(
    'GOOGLE_MAPS_API_KEY',
    defaultValue: '',
  );

  static const bool allowLocalDemoAuth = bool.fromEnvironment(
    'ROUTEVANA_ALLOW_DEMO_AUTH',
    defaultValue: true,
  );
}
