import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:routevana_passenger/config/app_config.dart';

class ApiException implements Exception {
  const ApiException({
    required this.code,
    required this.message,
    this.statusCode,
    this.requestId,
  });

  final String code;
  final String message;
  final int? statusCode;
  final String? requestId;

  @override
  String toString() => 'ApiException($code, $message)';
}

/// Stateless HTTP wrapper speaking the RouteVana `/api/v1` contract.
class ApiClient {
  ApiClient({
    http.Client? httpClient,
    this.baseUrl = AppConfig.apiBaseUrl,
  }) : _httpClient = httpClient;

  final http.Client? _httpClient;
  final String baseUrl;

  Future<Map<String, dynamic>> postSession(String bearerToken) async {
    return _sendObject(
      method: 'POST',
      path: '/auth/session',
      bearerToken: bearerToken,
    );
  }

  Future<Map<String, dynamic>> getMyProfile(String bearerToken) async {
    return _sendObject(
      method: 'GET',
      path: '/users/me',
      bearerToken: bearerToken,
    );
  }

  Future<Map<String, dynamic>> updateMyProfile(
    String bearerToken, {
    String? fullName,
    String? preferredLanguage,
    String? accessibilityNeeds,
  }) async {
    final payload = <String, dynamic>{
      if (fullName != null) 'full_name': fullName,
      if (preferredLanguage != null) 'preferred_language': preferredLanguage,
      if (accessibilityNeeds != null) 'accessibility_needs': accessibilityNeeds,
    };
    return _sendObject(
      method: 'PATCH',
      path: '/users/me',
      bearerToken: bearerToken,
      body: payload,
    );
  }

  Future<List<Map<String, dynamic>>> fetchRoutes({
    String? query,
    bool evOnly = false,
  }) async {
    final params = <String, String>{
      if (query != null && query.trim().isNotEmpty) 'q': query.trim(),
      if (evOnly) 'ev_only': 'true',
    };
    final uri = Uri.parse('$baseUrl/routes').replace(
      queryParameters: params.isEmpty ? null : params,
    );
    return _sendList(uri);
  }

  Future<Map<String, dynamic>> fetchRouteDetail(String routeId) async {
    return _sendObject(
      method: 'GET',
      path: '/routes/$routeId',
    );
  }

  Future<List<Map<String, dynamic>>> fetchNearbyStops({
    required double lat,
    required double lng,
    double radiusM = 3000,
  }) async {
    final uri = Uri.parse('$baseUrl/stops/nearby').replace(
      queryParameters: <String, String>{
        'lat': lat.toString(),
        'lng': lng.toString(),
        'radius_m': radiusM.toString(),
      },
    );
    return _sendList(uri);
  }

  Future<Map<String, dynamic>> fetchRouteLiveVehicles(String routeId) async {
    return _sendObject(
      method: 'GET',
      path: '/tracking/routes/$routeId/live',
    );
  }

  Future<Map<String, dynamic>> fetchArrivalPrediction({
    required String routeId,
    required String stopId,
  }) async {
    final uri = Uri.parse('$baseUrl/predictions/arrival').replace(
      queryParameters: <String, String>{'route_id': routeId, 'stop_id': stopId},
    );
    final res = await _performRequest(method: 'GET', uri: uri);
    final decoded = _tryDecode(res.body);
    return decoded is Map<String, dynamic> ? decoded : <String, dynamic>{};
  }

  Future<List<Map<String, dynamic>>> fetchTrafficSegments() async {
    return _sendList(Uri.parse('$baseUrl/traffic/segments'));
  }

  Future<Map<String, dynamic>> recommendRoutes({
    required String originStopId,
    required String destinationStopId,
    String priority = 'balanced',
    String algorithm = 'astar',
    bool preferEv = true,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/optimization/routes/recommend',
      body: <String, dynamic>{
        'origin_stop_id': originStopId,
        'destination_stop_id': destinationStopId,
        'priority': priority,
        'algorithm': algorithm,
        'prefer_ev': preferEv,
      },
    );
  }

  Future<Map<String, dynamic>> estimateEmissions({
    required double distanceKm,
    String selectedMode = 'electric_bus',
    double busOccupancy = 22.0,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/emissions/estimate',
      body: <String, dynamic>{
        'distance_km': distanceKm,
        'selected_mode': selectedMode,
        'bus_occupancy': busOccupancy,
      },
    );
  }

  Future<Map<String, dynamic>> quoteTicketFare({
    required String routeId,
    required String originStopId,
    required String destinationStopId,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/tickets/quote',
      body: <String, dynamic>{
        'route_id': routeId,
        'origin_stop_id': originStopId,
        'destination_stop_id': destinationStopId,
      },
    );
  }

  Future<Map<String, dynamic>> checkoutPaymentSandbox(
    String bearerToken, {
    required String routeId,
    required String originStopId,
    required String destinationStopId,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/payments/checkout',
      bearerToken: bearerToken,
      body: <String, dynamic>{
        'route_id': routeId,
        'origin_stop_id': originStopId,
        'destination_stop_id': destinationStopId,
      },
    );
  }

  Future<Map<String, dynamic>> issueQrTicket(
    String bearerToken, {
    required String paymentId,
    required String routeId,
    required String originStopId,
    required String destinationStopId,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/tickets',
      bearerToken: bearerToken,
      body: <String, dynamic>{
        'payment_id': paymentId,
        'route_id': routeId,
        'origin_stop_id': originStopId,
        'destination_stop_id': destinationStopId,
      },
    );
  }

  Future<List<Map<String, dynamic>>> fetchMyPayments(String bearerToken) async {
    final res = await _performRequest(
      method: 'GET',
      uri: Uri.parse('$baseUrl/payments/me'),
      bearerToken: bearerToken,
    );
    final decoded = _tryDecode(res.body);
    return decoded is List ? decoded.whereType<Map<String, dynamic>>().toList() : <Map<String, dynamic>>[];
  }

  Future<Map<String, dynamic>> fetchEcoBalance(String bearerToken) async {
    return _sendObject(
      method: 'GET',
      path: '/rewards/balance',
      bearerToken: bearerToken,
    );
  }

  Future<List<Map<String, dynamic>>> fetchRewardCatalogue() async {
    return _sendList(Uri.parse('$baseUrl/rewards/catalogue'));
  }

  Future<Map<String, dynamic>> redeemEcoReward(
    String bearerToken, {
    required String rewardId,
  }) async {
    return _sendObject(
      method: 'POST',
      path: '/rewards/redeem',
      bearerToken: bearerToken,
      body: <String, dynamic>{'reward_id': rewardId},
    );
  }

  Future<Map<String, dynamic>> _sendObject({
    required String method,
    required String path,
    String? bearerToken,
    Map<String, dynamic>? body,
  }) async {
    final response = await _performRequest(
      method: method,
      uri: Uri.parse('$baseUrl$path'),
      bearerToken: bearerToken,
      body: body,
    );
    final decoded = _tryDecode(response.body);
    if (decoded is Map<String, dynamic>) return decoded;
    return <String, dynamic>{};
  }

  Future<List<Map<String, dynamic>>> _sendList(Uri uri) async {
    final response = await _performRequest(method: 'GET', uri: uri);
    final decoded = _tryDecode(response.body);
    if (decoded is List) {
      return decoded.whereType<Map<String, dynamic>>().toList();
    }
    return <Map<String, dynamic>>[];
  }

  Future<http.Response> _performRequest({
    required String method,
    required Uri uri,
    String? bearerToken,
    Map<String, dynamic>? body,
  }) async {
    final client = _httpClient ?? http.Client();
    final headers = <String, String>{
      if (bearerToken != null && bearerToken.isNotEmpty) 'Authorization': 'Bearer $bearerToken',
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };

    const timeout = Duration(seconds: 4);
    final http.Response response;
    if (method == 'GET') {
      response = await client.get(uri, headers: headers).timeout(timeout);
    } else if (method == 'POST') {
      response = await client
          .post(uri, headers: headers, body: body != null ? jsonEncode(body) : null)
          .timeout(timeout);
    } else if (method == 'PATCH') {
      response = await client
          .patch(uri, headers: headers, body: body != null ? jsonEncode(body) : null)
          .timeout(timeout);
    } else {
      throw UnsupportedError('Unsupported HTTP method: $method');
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response;
    }

    final decoded = _tryDecode(response.body);
    if (decoded is Map<String, dynamic>) {
      final errObj = decoded['error'];
      if (errObj is Map<String, dynamic>) {
        throw ApiException(
          code: errObj['code']?.toString() ?? 'HTTP_${response.statusCode}',
          message: errObj['message']?.toString() ?? 'Request failed',
          statusCode: response.statusCode,
          requestId: decoded['request_id']?.toString(),
        );
      }
    }

    throw ApiException(
      code: 'HTTP_${response.statusCode}',
      message: 'Backend request failed with status ${response.statusCode}.',
      statusCode: response.statusCode,
    );
  }

  Object? _tryDecode(String body) {
    if (body.trim().isEmpty) return null;
    return jsonDecode(body);
  }
}
