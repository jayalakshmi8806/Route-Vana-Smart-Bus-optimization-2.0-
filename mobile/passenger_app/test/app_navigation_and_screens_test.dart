import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:routevana_passenger/main.dart';
import 'package:routevana_passenger/services/api_client.dart';
import 'package:routevana_passenger/services/local_cache_service.dart';
import 'package:routevana_passenger/services/location_service.dart';

class _FakeLocationService implements LocationService {
  @override
  Future<LocationPermissionResult> requestCurrentPosition() async {
    return const LocationPermissionResult(
      granted: true,
      position: PassengerPosition(latitude: 12.9762, longitude: 77.5713),
    );
  }
}

void main() {
  testWidgets('Onboarding -> Auth validation -> Home Dashboard -> Search, Ticket & Accessibility checks', (
    WidgetTester tester,
  ) async {
    final semanticsHandle = tester.ensureSemantics();
    final store = InMemoryKeyValueStore();
    await tester.pumpWidget(RouteVanaPassengerApp(store: store));

    // Splash initializes and redirects to Onboarding on first launch
    await tester.pumpAndSettle();
    expect(find.text('Move Smarter Every Day'), findsOneWidget);

    // Skip onboarding -> lands on Sign In screen
    await tester.tap(find.text('Skip'));
    await tester.pumpAndSettle();
    expect(find.text('Welcome back'), findsOneWidget);

    await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
    await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(tester, meetsGuideline(textContrastGuideline));

    // Invalid form shows validation error
    await tester.tap(find.byKey(const Key('auth_submit_button')));
    await tester.pump();
    expect(find.text('Enter a valid email address'), findsOneWidget);

    // Valid sign in navigates to Home Dashboard
    await tester.enterText(
      find.byKey(const Key('auth_email_field')),
      'asha@routevana.example',
    );
    await tester.enterText(
      find.byKey(const Key('auth_password_field')),
      'secret123',
    );
    await tester.tap(find.byKey(const Key('auth_submit_button')));
    await tester.pumpAndSettle();

    expect(find.text('Live Bus Tracking'), findsOneWidget);
    expect(find.text('140 Eco-Points'), findsOneWidget);
    await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
    await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(tester, meetsGuideline(textContrastGuideline));

    // Navigate to Routes tab and filter
    await tester.tap(find.text('Routes'));
    await tester.pumpAndSettle();
    expect(find.text('Search Routes'), findsOneWidget);

    await tester.enterText(
      find.byKey(const Key('search_routes_input')),
      'NonExistentRouteXYZ',
    );
    await tester.pump();
    expect(find.text('No matching routes'), findsOneWidget);

    await tester.tap(find.text('Reset Filters'));
    await tester.pump();
    expect(find.textContaining('EV-12'), findsWidgets);

    // Navigate to Tickets tab and book a sandbox ticket
    await tester.tap(find.text('Tickets'));
    await tester.pumpAndSettle();
    expect(find.text('Digital Ticket Wallet'), findsOneWidget);

    await tester.tap(find.text('Book Ticket'));
    await tester.pumpAndSettle();
    expect(find.text('Book QR Ticket'), findsOneWidget);

    await tester.tap(find.byKey(const Key('confirm_sandbox_booking_btn')));
    await tester.pumpAndSettle();
    expect(find.text('RV-SANDBOX-2026-002'), findsOneWidget);

    // Navigate to Profile tab -> toggle dark theme -> check dark contrast & Offline Info
    await tester.tap(find.text('Profile'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('dark_mode_switch')));
    await tester.pumpAndSettle();
    await expectLater(tester, meetsGuideline(textContrastGuideline));

    await tester.ensureVisible(find.text('Offline Travel Information'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Offline Travel Information'));
    await tester.pumpAndSettle();
    expect(find.text('Offline Cache Active'), findsOneWidget);
    expect(
      find.textContaining('Live bus GPS tracking and live LSTM arrival predictions are unavailable offline.'),
      findsOneWidget,
    );

    semanticsHandle.dispose();
  });

  testWidgets('Home Dashboard handles 2.0x text scaling without overflow', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    await tester.pumpWidget(
      MediaQuery(
        data: const MediaQueryData(textScaler: TextScaler.linear(2.0)),
        child: RouteVanaPassengerApp(store: store),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Hi, Asha Commuter'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Live Bus Tracking'), 200);
    expect(find.text('Live Bus Tracking'), findsOneWidget);
  });

  testWidgets('Routes and Nearby Stops sync from /api/v1 and persist offline cache', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    final mockHttp = MockClient((request) async {
      if (request.url.path.endsWith('/routes')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'rt-live-1',
              'route_code': 'EV-99',
              'name': 'Live Metro Eco Loop',
              'origin_name': 'North Hub',
              'destination_name': 'South Campus',
              'distance_km': 11.4,
              'estimated_duration_min': 24,
              'base_fare': 2.0,
              'ev_preferred': true,
              'is_active': true,
              'stop_names': ['North Hub', 'Midtown Plaza', 'South Campus'],
              'departure_times': ['08:05', '08:25'],
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/stops/nearby')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'st-live-1',
              'stop_code': 'NH-01',
              'name': 'North Hub Terminal',
              'latitude': 12.97,
              'longitude': 77.57,
              'shelter_available': true,
              'wheelchair_accessible': true,
              'created_at': '2026-12-13T10:00:00Z',
              'distance_m': 145.0,
            },
          ]),
          200,
        );
      }
      return http.Response('{"error":{"code":"NOT_FOUND","message":"Not found"}}', 404);
    });

    await tester.pumpWidget(
      RouteVanaPassengerApp(
        store: store,
        apiClient: ApiClient(httpClient: mockHttp, baseUrl: 'http://localhost:8000/api/v1'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Routes'));
    await tester.pumpAndSettle();

    expect(find.text('Backend Synced (/api/v1)'), findsOneWidget);
    expect(find.textContaining('EV-99'), findsOneWidget);

    // Verify synced route was cached for offline travel pack
    final cached = await store.getString('rv_cached_routes_json');
    expect(cached, isNotNull);
    expect(cached, contains('EV-99'));
  });

  testWidgets('Live Bus Tracking renders backend live vehicles and device location permission', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    final mockHttp = MockClient((request) async {
      if (request.url.path.endsWith('/routes')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'rt-live-1',
              'route_code': 'EV-99',
              'name': 'Live Metro Eco Loop',
              'origin_name': 'North Hub',
              'destination_name': 'South Campus',
              'distance_km': 11.4,
              'estimated_duration_min': 24,
              'base_fare': 2.0,
              'ev_preferred': true,
              'is_active': true,
              'stop_names': ['North Hub', 'South Campus'],
              'departure_times': ['08:05'],
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/routes/rt-live-1')) {
        return http.Response(
          jsonEncode({
            'id': 'rt-live-1',
            'route_code': 'EV-99',
            'name': 'Live Metro Eco Loop',
            'origin_name': 'North Hub',
            'destination_name': 'South Campus',
            'distance_km': 11.4,
            'estimated_duration_min': 24,
            'base_fare': 2.0,
            'ev_preferred': true,
            'is_active': true,
            'stops': [
              {
                'stop_id': 's1',
                'stop_code': 'NH-01',
                'stop_name': 'North Hub',
                'latitude': 12.970,
                'longitude': 77.570,
                'stop_sequence': 1,
                'distance_from_start_km': 0.0,
                'scheduled_offset_min': 0,
                'wheelchair_accessible': true,
              },
              {
                'stop_id': 's2',
                'stop_code': 'SC-02',
                'stop_name': 'South Campus',
                'latitude': 12.990,
                'longitude': 77.590,
                'stop_sequence': 2,
                'distance_from_start_km': 11.4,
                'scheduled_offset_min': 24,
                'wheelchair_accessible': true,
              },
            ],
            'schedules': <Object>[],
          }),
          200,
        );
      }
      if (request.url.path.endsWith('/tracking/routes/rt-live-1/live')) {
        return http.Response(
          jsonEncode({
            'route_id': 'rt-live-1',
            'route_code': 'EV-99',
            'route_name': 'Live Metro Eco Loop',
            'contains_simulated_data': false,
            'active_vehicles': [
              {
                'vehicle_id': 'veh-1',
                'bus_code': 'BUS-99',
                'route_id': 'rt-live-1',
                'route_code': 'EV-99',
                'is_ev': true,
                'latitude': 12.980,
                'longitude': 77.580,
                'speed_kmh': 36.0,
                'next_stop_name': 'South Campus',
                'route_progress_pct': 50.0,
                'estimated_eta_minutes': 4.2,
                'occupancy_level': 'LOW',
                'capacity': 45,
                'is_simulated': false,
                'data_source': 'device_gps',
                'last_updated_at': '2026-12-13T12:00:00Z',
              },
            ],
          }),
          200,
        );
      }
      if (request.url.path.endsWith('/stops/nearby')) {
        return http.Response(jsonEncode(<Object>[]), 200);
      }
      return http.Response('{}', 404);
    });

    await tester.pumpWidget(
      RouteVanaPassengerApp(
        store: store,
        apiClient: ApiClient(httpClient: mockHttp, baseUrl: 'http://localhost:8000/api/v1'),
        locationService: _FakeLocationService(),
      ),
    );
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.text('Track'), 200);
    await tester.tap(find.text('Track'));
    await tester.pumpAndSettle();

    expect(find.text('Live Device GPS (/api/v1/tracking)'), findsOneWidget);
    expect(find.text('BUS-99 (EV)'), findsOneWidget);
    expect(find.text('LIVE DEVICE GPS'), findsOneWidget);

    await tester.tap(find.byTooltip('Show my location'));
    await tester.pumpAndSettle();
    expect(find.text('Showing your device location on map.'), findsOneWidget);
  });

  testWidgets('Bus Arrival Predictions renders LSTM ETA, baseline, and traffic state', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    final mockHttp = MockClient((request) async {
      if (request.url.path.endsWith('/routes')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'rt-live-1',
              'route_code': 'EV-99',
              'name': 'Live Metro Eco Loop',
              'origin_name': 'North Hub',
              'destination_name': 'South Campus',
              'distance_km': 11.4,
              'estimated_duration_min': 24,
              'base_fare': 2.0,
              'ev_preferred': true,
              'is_active': true,
              'stop_names': ['North Hub', 'South Campus'],
              'departure_times': ['08:05'],
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/stops/nearby')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'st-live-1',
              'stop_code': 'NH-01',
              'name': 'North Hub Terminal',
              'latitude': 12.97,
              'longitude': 77.57,
              'shelter_available': true,
              'wheelchair_accessible': true,
              'created_at': '2026-12-13T10:00:00Z',
              'distance_m': 145.0,
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/traffic/segments')) {
        return http.Response(
          jsonEncode([
            {
              'route_id': 'rt-live-1',
              'route_code': 'EV-99',
              'route_name': 'Live Metro Eco Loop',
              'congestion_level': 'MODERATE',
              'average_speed_kmh': 23.4,
              'predicted_delay_minutes': 4.1,
              'congestion_index': 0.44,
              'data_source': 'model_estimated',
              'observed_at': '2026-12-13T12:00:00Z',
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/predictions/arrival')) {
        return http.Response(
          jsonEncode({
            'route_id': 'rt-live-1',
            'route_code': 'EV-99',
            'stop_id': 'st-live-1',
            'stop_name': 'North Hub Terminal',
            'predicted_eta_minutes': 5.4,
            'baseline_eta_minutes': 6.0,
            'traffic_level': 'MODERATE',
            'traffic_data_source': 'model_estimated',
            'model_version': 'lstm-arrival-v1',
            'is_experimental': true,
            'trained_on_sample_data': true,
            'validation_metrics': {
              'lstm': {'mae_minutes': 0.55, 'rmse_minutes': 0.72, 'mape_percent': 6.4},
            },
            'predicted_at': '2026-12-13T12:00:00Z',
          }),
          200,
        );
      }
      return http.Response('{}', 404);
    });

    await tester.pumpWidget(
      RouteVanaPassengerApp(
        store: store,
        apiClient: ApiClient(httpClient: mockHttp, baseUrl: 'http://localhost:8000/api/v1'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.text('All ETAs'), 200);
    await tester.tap(find.text('All ETAs'));
    await tester.pumpAndSettle();

    expect(find.text('Experimental LSTM AI (/api/v1/predictions)'), findsOneWidget);
    expect(find.text('LSTM Predicted ETA: 5.4 min'), findsOneWidget);
    expect(find.text('Speed-Distance Baseline ETA: 6.0 min'), findsOneWidget);
    expect(find.text('MODERATE'), findsOneWidget);
  });

  testWidgets('Search Routes renders ranked A* route optimization alternatives', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    final mockHttp = MockClient((request) async {
      if (request.url.path.endsWith('/routes')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'rt-live-1',
              'route_code': 'EV-99',
              'name': 'Live Metro Eco Loop',
              'origin_name': 'North Hub',
              'destination_name': 'South Campus',
              'distance_km': 11.4,
              'estimated_duration_min': 24,
              'base_fare': 2.0,
              'ev_preferred': true,
              'is_active': true,
              'stop_names': ['North Hub', 'South Campus'],
              'departure_times': ['08:05'],
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/stops/nearby')) {
        return http.Response(
          jsonEncode([
            {
              'id': 'st-1',
              'stop_code': 'NH-01',
              'name': 'North Hub',
              'latitude': 12.97,
              'longitude': 77.57,
              'shelter_available': true,
              'wheelchair_accessible': true,
              'created_at': '2026-12-13T10:00:00Z',
              'distance_m': 145.0,
            },
            {
              'id': 'st-2',
              'stop_code': 'SC-02',
              'name': 'South Campus',
              'latitude': 12.99,
              'longitude': 77.60,
              'shelter_available': true,
              'wheelchair_accessible': true,
              'created_at': '2026-12-13T10:00:00Z',
              'distance_m': 2400.0,
            },
          ]),
          200,
        );
      }
      if (request.url.path.endsWith('/optimization/routes/recommend')) {
        return http.Response(
          jsonEncode({
            'origin_stop_id': 'st-1',
            'destination_stop_id': 'st-2',
            'priority': 'balanced',
            'algorithm': 'astar',
            'emission_disclosure': 'Documented factor estimate',
            'recommendations': [
              {
                'rank': 1,
                'algorithm_used': 'astar',
                'route_codes': ['EV-99'],
                'stop_ids': ['st-1', 'st-2'],
                'stop_names': ['North Hub', 'South Campus'],
                'total_distance_km': 11.4,
                'total_time_min': 22.0,
                'estimated_emissions_kg': 0.28,
                'estimated_operating_cost': 10.8,
                'transfers': 0,
                'uses_ev': true,
                'objective_score': 14.5,
                'explanations': ['Prioritized zero-tailpipe EV corridor.'],
                'segments': <Object>[],
              },
            ],
          }),
          200,
        );
      }
      return http.Response('{}', 404);
    });

    await tester.pumpWidget(
      RouteVanaPassengerApp(
        store: store,
        apiClient: ApiClient(httpClient: mockHttp, baseUrl: 'http://localhost:8000/api/v1'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.tap(find.text('Routes'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('smart_optimize_routes_btn')));
    await tester.pumpAndSettle();

    expect(find.text('Optimized Alternatives (A* Search)'), findsOneWidget);
    expect(find.text('Prioritized zero-tailpipe EV corridor.'), findsOneWidget);
  });

  testWidgets('Carbon Footprint Dashboard displays backend emission estimate and disclosure', (
    WidgetTester tester,
  ) async {
    final store = InMemoryKeyValueStore();
    await store.setBool('rv_has_onboarded', true);
    await store.setString('rv_session_name', 'Asha Commuter');

    final mockHttp = MockClient((request) async {
      if (request.url.path.endsWith('/emissions/estimate')) {
        return http.Response(
          jsonEncode({
            'distance_km': 14.2,
            'selected_mode': 'electric_bus',
            'estimated_trip_emissions_kg': 0.325,
            'baseline_car_emissions_kg': 2.024,
            'estimated_emissions_avoided_kg': 1.699,
            'is_estimate': true,
            'assumptions': {'bus_occupancy': 22.0, 'car_occupancy': 1.2},
            'disclosure': 'Planning estimates from documented emission factors, not direct measurements.',
            'comparisons': [
              {
                'mode': 'electric_bus',
                'label': 'Electric Bus (EV)',
                'vehicle_category': 'bus',
                'fuel_or_energy': 'grid_electricity',
                'assumed_occupancy': 22.0,
                'vehicle_emission_factor_kg_per_km': 0.504,
                'passenger_emission_factor_kg_per_km': 0.0229,
                'estimated_trip_emissions_kg': 0.325,
                'reference': 'Grid proxy',
              },
              {
                'mode': 'petrol_car',
                'label': 'Private Petrol Car',
                'vehicle_category': 'passenger_car',
                'fuel_or_energy': 'petrol',
                'assumed_occupancy': 1.2,
                'vehicle_emission_factor_kg_per_km': 0.171,
                'passenger_emission_factor_kg_per_km': 0.1425,
                'estimated_trip_emissions_kg': 2.024,
                'reference': 'DEFRA proxy',
              },
            ],
          }),
          200,
        );
      }
      return http.Response('{}', 404);
    });

    await tester.pumpWidget(
      RouteVanaPassengerApp(
        store: store,
        apiClient: ApiClient(httpClient: mockHttp, baseUrl: 'http://localhost:8000/api/v1'),
      ),
    );
    await tester.pumpAndSettle();

    await tester.scrollUntilVisible(find.text('Carbon Impact'), 200);
    await tester.ensureVisible(find.text('Carbon Impact'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Carbon Impact'));
    await tester.pumpAndSettle();

    expect(find.text('Documented-Factor Estimates (/api/v1/emissions)'), findsOneWidget);
    expect(find.text('Estimated CO2e Avoided (EV Bus vs. Car): 1.70 kg CO2e'), findsOneWidget);
    expect(
      find.text('Planning estimates from documented emission factors, not direct measurements.'),
      findsOneWidget,
    );
  });
}
