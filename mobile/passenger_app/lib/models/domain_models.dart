import 'package:flutter/foundation.dart';

enum DataSourceStatus { backendSynced, offlineCached, previewFallback }

@immutable
class PassengerProfile {
  const PassengerProfile({
    required this.id,
    required this.fullName,
    required this.role,
    required this.authProvider,
    this.email,
    this.phoneNumber,
    this.preferredLanguage = 'en',
    this.accessibilityNeeds,
    this.isBackendSynced = false,
  });

  final String id;
  final String fullName;
  final String role;
  final String authProvider;
  final String? email;
  final String? phoneNumber;
  final String preferredLanguage;
  final String? accessibilityNeeds;
  final bool isBackendSynced;

  factory PassengerProfile.fromApiJson(Map<String, dynamic> json) {
    return PassengerProfile(
      id: json['id']?.toString() ?? '',
      fullName: json['full_name']?.toString() ?? 'RouteVana Commuter',
      role: json['role']?.toString() ?? 'passenger',
      authProvider: json['auth_provider']?.toString() ?? 'password',
      email: json['email']?.toString(),
      phoneNumber: json['phone_number']?.toString(),
      isBackendSynced: true,
    );
  }

  PassengerProfile copyWith({
    String? fullName,
    String? preferredLanguage,
    String? accessibilityNeeds,
    bool? isBackendSynced,
  }) {
    return PassengerProfile(
      id: id,
      fullName: fullName ?? this.fullName,
      role: role,
      authProvider: authProvider,
      email: email,
      phoneNumber: phoneNumber,
      preferredLanguage: preferredLanguage ?? this.preferredLanguage,
      accessibilityNeeds: accessibilityNeeds ?? this.accessibilityNeeds,
      isBackendSynced: isBackendSynced ?? this.isBackendSynced,
    );
  }
}

@immutable
class TransitRoute {
  const TransitRoute({
    required this.id,
    required this.routeCode,
    required this.name,
    required this.origin,
    required this.destination,
    required this.distanceKm,
    required this.durationMin,
    required this.baseFare,
    required this.isEvPreferred,
    required this.stops,
    required this.scheduleTimes,
    this.isSampleData = true,
  });

  final String id;
  final String routeCode;
  final String name;
  final String origin;
  final String destination;
  final double distanceKm;
  final int durationMin;
  final double baseFare;
  final bool isEvPreferred;
  final List<String> stops;
  final List<String> scheduleTimes;
  final bool isSampleData;

  factory TransitRoute.fromApiJson(Map<String, dynamic> json, {bool isSampleData = false}) {
    final rawStops = json['stop_names'];
    final detailStops = json['stops'];
    List<String> stopNames = <String>[];
    if (rawStops is List && rawStops.isNotEmpty) {
      stopNames = rawStops.map((e) => e.toString()).toList();
    } else if (detailStops is List && detailStops.isNotEmpty) {
      stopNames = detailStops
          .whereType<Map<String, dynamic>>()
          .map((e) => e['stop_name']?.toString() ?? '')
          .where((s) => s.isNotEmpty)
          .toList();
    }

    final rawDepartures = json['departure_times'];
    final detailSchedules = json['schedules'];
    List<String> departures = <String>[];
    if (rawDepartures is List && rawDepartures.isNotEmpty) {
      departures = rawDepartures.map((e) => e.toString()).toList();
    } else if (detailSchedules is List && detailSchedules.isNotEmpty) {
      departures = detailSchedules
          .whereType<Map<String, dynamic>>()
          .map((e) => e['departure_time']?.toString() ?? '')
          .where((s) => s.length >= 5)
          .map((s) => s.substring(0, 5))
          .toList();
    }

    final originName = json['origin_name']?.toString() ?? json['origin']?.toString() ?? '';
    final destinationName = json['destination_name']?.toString() ?? json['destination']?.toString() ?? '';
    if (stopNames.isEmpty && originName.isNotEmpty && destinationName.isNotEmpty) {
      stopNames = <String>[originName, destinationName];
    }

    return TransitRoute(
      id: json['id']?.toString() ?? '',
      routeCode: json['route_code']?.toString() ?? '',
      name: json['name']?.toString() ?? '',
      origin: originName,
      destination: destinationName,
      distanceKm: (json['distance_km'] as num?)?.toDouble() ?? 0.0,
      durationMin: (json['estimated_duration_min'] as num?)?.toInt() ?? 0,
      baseFare: (json['base_fare'] as num?)?.toDouble() ?? 0.0,
      isEvPreferred: json['ev_preferred'] == true,
      stops: stopNames,
      scheduleTimes: departures,
      isSampleData: isSampleData,
    );
  }

  Map<String, dynamic> toJson() => <String, dynamic>{
        'id': id,
        'route_code': routeCode,
        'name': name,
        'origin_name': origin,
        'destination_name': destination,
        'distance_km': distanceKm,
        'estimated_duration_min': durationMin,
        'base_fare': baseFare,
        'ev_preferred': isEvPreferred,
        'stop_names': stops,
        'departure_times': scheduleTimes,
      };
}

@immutable
class BusStopItem {
  const BusStopItem({
    required this.id,
    required this.stopCode,
    required this.name,
    required this.distanceMeters,
    required this.wheelchairAccessible,
    required this.nextArrivals,
    this.isSampleData = true,
  });

  final String id;
  final String stopCode;
  final String name;
  final int distanceMeters;
  final bool wheelchairAccessible;
  final List<String> nextArrivals;
  final bool isSampleData;

  factory BusStopItem.fromApiJson(Map<String, dynamic> json, {bool isSampleData = false}) {
    final rawArrivals = json['next_arrivals'];
    return BusStopItem(
      id: json['id']?.toString() ?? '',
      stopCode: json['stop_code']?.toString() ?? '',
      name: json['name']?.toString() ?? '',
      distanceMeters: (json['distance_m'] as num?)?.round() ?? 0,
      wheelchairAccessible: json['wheelchair_accessible'] == true,
      nextArrivals: rawArrivals is List
          ? rawArrivals.map((e) => e.toString()).toList()
          : const <String>[],
      isSampleData: isSampleData,
    );
  }

  Map<String, dynamic> toJson() => <String, dynamic>{
        'id': id,
        'stop_code': stopCode,
        'name': name,
        'distance_m': distanceMeters,
        'wheelchair_accessible': wheelchairAccessible,
        'next_arrivals': nextArrivals,
      };
}

@immutable
class DigitalTicket {
  const DigitalTicket({
    required this.id,
    required this.ticketCode,
    required this.routeCode,
    required this.routeName,
    required this.originStop,
    required this.destinationStop,
    required this.fareAmount,
    required this.status,
    required this.expiresAtLabel,
    required this.isSandbox,
    this.qrPayload,
  });

  final String id;
  final String ticketCode;
  final String routeCode;
  final String routeName;
  final String originStop;
  final String destinationStop;
  final double fareAmount;
  final String status;
  final String expiresAtLabel;
  final bool isSandbox;
  final String? qrPayload;

  factory DigitalTicket.fromApiJson(
    Map<String, dynamic> json, {
    required String routeCode,
    required String routeName,
    required String originStop,
    required String destinationStop,
  }) {
    return DigitalTicket(
      id: json['id']?.toString() ?? '',
      ticketCode: json['ticket_code']?.toString() ?? '',
      routeCode: routeCode,
      routeName: routeName,
      originStop: originStop,
      destinationStop: destinationStop,
      fareAmount: (json['fare_amount'] as num?)?.toDouble() ?? 0.0,
      status: json['status']?.toString() ?? 'ACTIVE',
      expiresAtLabel: json['expires_at']?.toString() ?? 'Valid today',
      isSandbox: json['is_sandbox'] != false,
      qrPayload: json['qr_payload']?.toString(),
    );
  }
}

@immutable
class PaymentRecord {
  const PaymentRecord({
    required this.id,
    required this.reference,
    required this.amount,
    required this.status,
    required this.refundStatus,
    required this.dateLabel,
    required this.isSandbox,
  });

  final String id;
  final String reference;
  final double amount;
  final String status;
  final String refundStatus;
  final String dateLabel;
  final bool isSandbox;

  factory PaymentRecord.fromApiJson(Map<String, dynamic> json) {
    return PaymentRecord(
      id: json['id']?.toString() ?? '',
      reference: json['gateway_reference']?.toString() ?? '',
      amount: (json['amount'] as num?)?.toDouble() ?? 0.0,
      status: json['status']?.toString() ?? 'SUCCEEDED',
      refundStatus: json['refund_status']?.toString() ?? 'NONE',
      dateLabel: json['created_at']?.toString() ?? '',
      isSandbox: json['is_sandbox'] != false,
    );
  }
}

@immutable
class AppNotificationItem {
  const AppNotificationItem({
    required this.id,
    required this.category,
    required this.title,
    required this.body,
    required this.timeLabel,
    this.isRead = false,
  });

  final String id;
  final String category;
  final String title;
  final String body;
  final String timeLabel;
  final bool isRead;

  AppNotificationItem copyWith({bool? isRead}) {
    return AppNotificationItem(
      id: id,
      category: category,
      title: title,
      body: body,
      timeLabel: timeLabel,
      isRead: isRead ?? this.isRead,
    );
  }
}

@immutable
class OfflineTravelSnapshot {
  const OfflineTravelSnapshot({
    required this.savedRoutes,
    required this.savedStops,
    required this.savedTickets,
    required this.travelInstructions,
    required this.lastUpdatedIso,
  });

  final List<TransitRoute> savedRoutes;
  final List<BusStopItem> savedStops;
  final List<DigitalTicket> savedTickets;
  final List<String> travelInstructions;
  final String lastUpdatedIso;
}

@immutable
class RouteStopPin {
  const RouteStopPin({
    required this.stopCode,
    required this.stopName,
    required this.latitude,
    required this.longitude,
  });

  final String stopCode;
  final String stopName;
  final double latitude;
  final double longitude;

  factory RouteStopPin.fromApiJson(Map<String, dynamic> json) {
    return RouteStopPin(
      stopCode: json['stop_code']?.toString() ?? '',
      stopName: json['stop_name']?.toString() ?? '',
      latitude: (json['latitude'] as num?)?.toDouble() ?? 0.0,
      longitude: (json['longitude'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

@immutable
class LiveVehicleTelemetry {
  const LiveVehicleTelemetry({
    required this.vehicleId,
    this.busCode,
    this.routeId,
    this.routeCode,
    required this.isEv,
    required this.latitude,
    required this.longitude,
    required this.speedKmh,
    this.nextStopName,
    required this.routeProgressPct,
    this.estimatedEtaMinutes,
    required this.occupancyLevel,
    required this.capacity,
    required this.isSimulated,
    required this.dataSource,
    required this.lastUpdatedLabel,
  });

  final String vehicleId;
  final String? busCode;
  final String? routeId;
  final String? routeCode;
  final bool isEv;
  final double latitude;
  final double longitude;
  final double speedKmh;
  final String? nextStopName;
  final double routeProgressPct;
  final double? estimatedEtaMinutes;
  final String occupancyLevel;
  final int capacity;
  final bool isSimulated;
  final String dataSource;
  final String lastUpdatedLabel;

  factory LiveVehicleTelemetry.fromApiJson(Map<String, dynamic> json) {
    return LiveVehicleTelemetry(
      vehicleId: json['vehicle_id']?.toString() ?? '',
      busCode: json['bus_code']?.toString(),
      routeId: json['route_id']?.toString(),
      routeCode: json['route_code']?.toString(),
      isEv: json['is_ev'] == true,
      latitude: (json['latitude'] as num?)?.toDouble() ?? 0.0,
      longitude: (json['longitude'] as num?)?.toDouble() ?? 0.0,
      speedKmh: (json['speed_kmh'] as num?)?.toDouble() ?? 0.0,
      nextStopName: json['next_stop_name']?.toString(),
      routeProgressPct: (json['route_progress_pct'] as num?)?.toDouble() ?? 0.0,
      estimatedEtaMinutes: (json['estimated_eta_minutes'] as num?)?.toDouble(),
      occupancyLevel: json['occupancy_level']?.toString() ?? 'UNKNOWN',
      capacity: (json['capacity'] as num?)?.toInt() ?? 45,
      isSimulated: json['is_simulated'] == true,
      dataSource: json['data_source']?.toString() ?? 'unknown',
      lastUpdatedLabel: json['last_updated_at']?.toString() ?? '',
    );
  }
}

@immutable
class ArrivalPredictionItem {
  const ArrivalPredictionItem({
    required this.routeCode,
    required this.stopName,
    required this.predictedEtaMinutes,
    required this.baselineEtaMinutes,
    required this.trafficLevel,
    required this.trafficDataSource,
    required this.modelVersion,
    required this.isExperimental,
    required this.trainedOnSampleData,
    this.maeMinutes,
  });

  final String routeCode;
  final String stopName;
  final double predictedEtaMinutes;
  final double baselineEtaMinutes;
  final String trafficLevel;
  final String trafficDataSource;
  final String modelVersion;
  final bool isExperimental;
  final bool trainedOnSampleData;
  final double? maeMinutes;

  factory ArrivalPredictionItem.fromApiJson(Map<String, dynamic> json) {
    final metrics = json['validation_metrics'];
    double? mae;
    if (metrics is Map<String, dynamic>) {
      final lstm = metrics['lstm'];
      if (lstm is Map<String, dynamic>) {
        mae = (lstm['mae_minutes'] as num?)?.toDouble();
      }
    }
    return ArrivalPredictionItem(
      routeCode: json['route_code']?.toString() ?? '',
      stopName: json['stop_name']?.toString() ?? '',
      predictedEtaMinutes: (json['predicted_eta_minutes'] as num?)?.toDouble() ?? 0.0,
      baselineEtaMinutes: (json['baseline_eta_minutes'] as num?)?.toDouble() ?? 0.0,
      trafficLevel: json['traffic_level']?.toString() ?? 'LOW',
      trafficDataSource: json['traffic_data_source']?.toString() ?? 'model_estimated',
      modelVersion: json['model_version']?.toString() ?? 'lstm-arrival-v1',
      isExperimental: json['is_experimental'] != false,
      trainedOnSampleData: json['trained_on_sample_data'] != false,
      maeMinutes: mae,
    );
  }
}

@immutable
class TrafficSegmentItem {
  const TrafficSegmentItem({
    required this.routeCode,
    required this.routeName,
    required this.congestionLevel,
    required this.averageSpeedKmh,
    required this.predictedDelayMinutes,
    required this.dataSource,
  });

  final String routeCode;
  final String routeName;
  final String congestionLevel;
  final double averageSpeedKmh;
  final double predictedDelayMinutes;
  final String dataSource;

  factory TrafficSegmentItem.fromApiJson(Map<String, dynamic> json) {
    return TrafficSegmentItem(
      routeCode: json['route_code']?.toString() ?? '',
      routeName: json['route_name']?.toString() ?? '',
      congestionLevel: json['congestion_level']?.toString() ?? 'LOW',
      averageSpeedKmh: (json['average_speed_kmh'] as num?)?.toDouble() ?? 0.0,
      predictedDelayMinutes: (json['predicted_delay_minutes'] as num?)?.toDouble() ?? 0.0,
      dataSource: json['data_source']?.toString() ?? 'model_estimated',
    );
  }
}

@immutable
class OptimizedRouteOption {
  const OptimizedRouteOption({
    required this.rank,
    required this.algorithmUsed,
    required this.routeCodes,
    required this.stopNames,
    required this.totalDistanceKm,
    required this.totalTimeMin,
    required this.estimatedEmissionsKg,
    required this.transfers,
    required this.usesEv,
    required this.explanations,
  });

  final int rank;
  final String algorithmUsed;
  final List<String> routeCodes;
  final List<String> stopNames;
  final double totalDistanceKm;
  final double totalTimeMin;
  final double estimatedEmissionsKg;
  final int transfers;
  final bool usesEv;
  final List<String> explanations;

  factory OptimizedRouteOption.fromApiJson(Map<String, dynamic> json) {
    return OptimizedRouteOption(
      rank: (json['rank'] as num?)?.toInt() ?? 1,
      algorithmUsed: json['algorithm_used']?.toString() ?? 'astar',
      routeCodes: (json['route_codes'] as List?)?.map((e) => e.toString()).toList() ?? const <String>[],
      stopNames: (json['stop_names'] as List?)?.map((e) => e.toString()).toList() ?? const <String>[],
      totalDistanceKm: (json['total_distance_km'] as num?)?.toDouble() ?? 0.0,
      totalTimeMin: (json['total_time_min'] as num?)?.toDouble() ?? 0.0,
      estimatedEmissionsKg: (json['estimated_emissions_kg'] as num?)?.toDouble() ?? 0.0,
      transfers: (json['transfers'] as num?)?.toInt() ?? 0,
      usesEv: json['uses_ev'] == true,
      explanations: (json['explanations'] as List?)?.map((e) => e.toString()).toList() ?? const <String>[],
    );
  }
}

@immutable
class EmissionComparisonMode {
  const EmissionComparisonMode({
    required this.mode,
    required this.label,
    required this.assumedOccupancy,
    required this.estimatedTripEmissionsKg,
    required this.reference,
  });

  final String mode;
  final String label;
  final double assumedOccupancy;
  final double estimatedTripEmissionsKg;
  final String reference;

  factory EmissionComparisonMode.fromApiJson(Map<String, dynamic> json) {
    return EmissionComparisonMode(
      mode: json['mode']?.toString() ?? '',
      label: json['label']?.toString() ?? '',
      assumedOccupancy: (json['assumed_occupancy'] as num?)?.toDouble() ?? 1.0,
      estimatedTripEmissionsKg: (json['estimated_trip_emissions_kg'] as num?)?.toDouble() ?? 0.0,
      reference: json['reference']?.toString() ?? '',
    );
  }
}

@immutable
class CarbonEstimateReport {
  const CarbonEstimateReport({
    required this.distanceKm,
    required this.selectedMode,
    required this.estimatedTripEmissionsKg,
    required this.baselineCarEmissionsKg,
    required this.estimatedEmissionsAvoidedKg,
    required this.disclosure,
    required this.comparisons,
  });

  final double distanceKm;
  final String selectedMode;
  final double estimatedTripEmissionsKg;
  final double baselineCarEmissionsKg;
  final double estimatedEmissionsAvoidedKg;
  final String disclosure;
  final List<EmissionComparisonMode> comparisons;

  factory CarbonEstimateReport.fromApiJson(Map<String, dynamic> json) {
    final rawComps = json['comparisons'];
    return CarbonEstimateReport(
      distanceKm: (json['distance_km'] as num?)?.toDouble() ?? 0.0,
      selectedMode: json['selected_mode']?.toString() ?? 'electric_bus',
      estimatedTripEmissionsKg: (json['estimated_trip_emissions_kg'] as num?)?.toDouble() ?? 0.0,
      baselineCarEmissionsKg: (json['baseline_car_emissions_kg'] as num?)?.toDouble() ?? 0.0,
      estimatedEmissionsAvoidedKg: (json['estimated_emissions_avoided_kg'] as num?)?.toDouble() ?? 0.0,
      disclosure: json['disclosure']?.toString() ?? '',
      comparisons: rawComps is List
          ? rawComps
              .whereType<Map<String, dynamic>>()
              .map((c) => EmissionComparisonMode.fromApiJson(c))
              .toList()
          : const <EmissionComparisonMode>[],
    );
  }
}
