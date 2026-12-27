import 'package:routevana_passenger/config/app_config.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/services/api_client.dart';
import 'package:routevana_passenger/services/local_cache_service.dart';

class AuthResult {
  const AuthResult({required this.profile, required this.token});

  final PassengerProfile profile;
  final String token;
}

/// Manages Firebase/backend session synchronization and local session persistence.
class AuthService {
  AuthService({
    required ApiClient apiClient,
    required KeyValueStore store,
  })  : _apiClient = apiClient,
        _store = store;

  static const String _keyHasOnboarded = 'rv_has_onboarded';
  static const String _keySessionName = 'rv_session_name';
  static const String _keySessionEmail = 'rv_session_email';
  static const String _keySessionProvider = 'rv_session_provider';
  static const String _keyDarkTheme = 'rv_dark_theme';

  final ApiClient _apiClient;
  final KeyValueStore _store;

  Future<bool> hasCompletedOnboarding() async =>
      (await _store.getBool(_keyHasOnboarded)) ?? false;

  Future<void> markOnboardingComplete() =>
      _store.setBool(_keyHasOnboarded, true);

  Future<bool> isDarkTheme() async =>
      (await _store.getBool(_keyDarkTheme)) ?? false;

  Future<void> setDarkTheme(bool dark) =>
      _store.setBool(_keyDarkTheme, dark);

  Future<PassengerProfile?> restoreCachedSession() async {
    final name = await _store.getString(_keySessionName);
    if (name == null || name.isEmpty) return null;
    final email = await _store.getString(_keySessionEmail);
    final provider = await _store.getString(_keySessionProvider) ?? 'password';
    return PassengerProfile(
      id: 'local-session',
      fullName: name,
      role: 'passenger',
      authProvider: provider,
      email: email,
      isBackendSynced: false,
    );
  }

  /// Authenticates with `/api/v1/auth/session` when a Firebase ID token is supplied,
  /// or creates a clearly labelled local preview session in development mode.
  Future<AuthResult> signIn({
    required String identifier,
    required String provider,
    String? firebaseIdToken,
  }) async {
    if (firebaseIdToken != null && firebaseIdToken.isNotEmpty) {
      final response = await _apiClient.postSession(firebaseIdToken);
      final userJson = response['user'] as Map<String, dynamic>? ?? <String, dynamic>{};
      final profile = PassengerProfile.fromApiJson(userJson);
      await _persistBasicSession(profile);
      return AuthResult(profile: profile, token: firebaseIdToken);
    }

    if (!AppConfig.allowLocalDemoAuth) {
      throw const ApiException(
        code: 'AUTH_TOKEN_REQUIRED',
        message: 'A verified Firebase ID token is required.',
      );
    }

    final trimmed = identifier.trim();
    final isPhone = provider == 'phone';
    final displayName = isPhone
        ? 'Commuter ${trimmed.length > 4 ? trimmed.substring(trimmed.length - 4) : trimmed}'
        : (trimmed.contains('@') ? trimmed.split('@').first : trimmed);

    final previewProfile = PassengerProfile(
      id: 'preview-${DateTime.now().millisecondsSinceEpoch}',
      fullName: displayName.isEmpty ? 'RouteVana Commuter' : displayName,
      role: 'passenger',
      authProvider: provider,
      email: isPhone ? null : trimmed,
      phoneNumber: isPhone ? trimmed : null,
      isBackendSynced: false,
    );
    await _persistBasicSession(previewProfile);
    return AuthResult(profile: previewProfile, token: '');
  }

  Future<void> _persistBasicSession(PassengerProfile profile) async {
    await _store.setString(_keySessionName, profile.fullName);
    if (profile.email != null) {
      await _store.setString(_keySessionEmail, profile.email!);
    }
    await _store.setString(_keySessionProvider, profile.authProvider);
  }

  Future<void> signOut() async {
    await _store.remove(_keySessionName);
    await _store.remove(_keySessionEmail);
    await _store.remove(_keySessionProvider);
  }
}
