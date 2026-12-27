import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:google_maps_flutter/google_maps_flutter.dart';
import 'package:routevana_passenger/config/app_config.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/services/location_service.dart';

/// Displays live buses, stops, selected & alternative routes, and optional passenger location.
/// Uses Google Maps SDK when GOOGLE_MAPS_API_KEY is supplied, or a deterministic
/// coordinate-plotted telemetry map canvas otherwise (without faking Google Maps tiles).
class LiveMapView extends StatelessWidget {
  const LiveMapView({
    super.key,
    required this.vehicles,
    required this.stopPins,
    this.alternativeStopPins = const <RouteStopPin>[],
    this.passengerPosition,
  });

  final List<LiveVehicleTelemetry> vehicles;
  final List<RouteStopPin> stopPins;
  final List<RouteStopPin> alternativeStopPins;
  final PassengerPosition? passengerPosition;

  @override
  Widget build(BuildContext context) {
    final hasMapsKey = AppConfig.googleMapsApiKey.trim().isNotEmpty;
    if (hasMapsKey) {
      return _buildGoogleMap(context);
    }
    return _buildTelemetryMapFallback(context);
  }

  Widget _buildGoogleMap(BuildContext context) {
    final initialLatLng = vehicles.isNotEmpty
        ? LatLng(vehicles.first.latitude, vehicles.first.longitude)
        : (stopPins.isNotEmpty
            ? LatLng(stopPins.first.latitude, stopPins.first.longitude)
            : const LatLng(12.9762, 77.5713));

    final markers = <Marker>{
      for (final stop in stopPins)
        Marker(
          markerId: MarkerId('stop_${stop.stopCode}'),
          position: LatLng(stop.latitude, stop.longitude),
          infoWindow: InfoWindow(title: stop.stopName, snippet: 'Stop ${stop.stopCode}'),
          icon: BitmapDescriptor.defaultMarkerWithHue(BitmapDescriptor.hueAzure),
        ),
      for (final bus in vehicles)
        Marker(
          markerId: MarkerId('bus_${bus.vehicleId}'),
          position: LatLng(bus.latitude, bus.longitude),
          infoWindow: InfoWindow(
            title: '${bus.busCode ?? bus.vehicleId} (${bus.isEv ? 'EV' : 'Bus'})',
            snippet: '${bus.speedKmh.toStringAsFixed(0)} km/h • Next: ${bus.nextStopName ?? 'N/A'}',
          ),
          icon: BitmapDescriptor.defaultMarkerWithHue(
            bus.isEv ? BitmapDescriptor.hueGreen : BitmapDescriptor.hueOrange,
          ),
        ),
    };

    final polylines = <Polyline>{
      if (stopPins.length >= 2)
        Polyline(
          polylineId: const PolylineId('selected_route'),
          color: RouteVanaColors.ecoGreen,
          width: 5,
          points: stopPins.map((s) => LatLng(s.latitude, s.longitude)).toList(),
        ),
      if (alternativeStopPins.length >= 2)
        Polyline(
          polylineId: const PolylineId('alternative_route'),
          color: RouteVanaColors.mobilityBlue,
          width: 4,
          patterns: <PatternItem>[PatternItem.dash(14), PatternItem.gap(8)],
          points: alternativeStopPins.map((s) => LatLng(s.latitude, s.longitude)).toList(),
        ),
    };

    return ClipRRect(
      borderRadius: BorderRadius.circular(16),
      child: SizedBox(
        height: 260,
        child: GoogleMap(
          initialCameraPosition: CameraPosition(target: initialLatLng, zoom: 13.5),
          markers: markers,
          polylines: polylines,
          myLocationEnabled: passengerPosition != null,
          myLocationButtonEnabled: passengerPosition != null,
          compassEnabled: true,
        ),
      ),
    );
  }

  Widget _buildTelemetryMapFallback(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Container(
      constraints: const BoxConstraints(minHeight: 240),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Theme.of(context).cardTheme.color,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Theme.of(context).colorScheme.outline),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              ProvenanceBadge(
                label: 'Google Maps Key Unset — Coordinate Telemetry Canvas',
                tone: BadgeTone.info,
              ),
            ],
          ),
          const SizedBox(height: 12),
          SizedBox(
            height: 168,
            width: double.infinity,
            child: Semantics(
              label: 'Coordinate map plotting ${stopPins.length} stops and ${vehicles.length} buses',
              child: CustomPaint(
                painter: _TelemetryRoutePainter(
                  stopPins: stopPins,
                  alternativeStopPins: alternativeStopPins,
                  vehicles: vehicles,
                  passengerPosition: passengerPosition,
                  isDark: Theme.of(context).brightness == Brightness.dark,
                ),
              ),
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Provide --dart-define=GOOGLE_MAPS_API_KEY=... to render live Google Maps tiles.',
            style: textTheme.bodyMedium,
          ),
        ],
      ),
    );
  }
}

class _TelemetryRoutePainter extends CustomPainter {
  const _TelemetryRoutePainter({
    required this.stopPins,
    required this.alternativeStopPins,
    required this.vehicles,
    required this.passengerPosition,
    required this.isDark,
  });

  final List<RouteStopPin> stopPins;
  final List<RouteStopPin> alternativeStopPins;
  final List<LiveVehicleTelemetry> vehicles;
  final PassengerPosition? passengerPosition;
  final bool isDark;

  @override
  void paint(Canvas canvas, Size size) {
    final bgPaint = Paint()
      ..color = isDark ? RouteVanaColors.deepForest : RouteVanaColors.cloudMist;
    canvas.drawRRect(
      RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(12)),
      bgPaint,
    );

    final allLats = <double>[
      ...stopPins.map((s) => s.latitude),
      ...alternativeStopPins.map((s) => s.latitude),
      ...vehicles.map((v) => v.latitude),
      if (passengerPosition != null) passengerPosition!.latitude,
    ];
    final allLngs = <double>[
      ...stopPins.map((s) => s.longitude),
      ...alternativeStopPins.map((s) => s.longitude),
      ...vehicles.map((v) => v.longitude),
      if (passengerPosition != null) passengerPosition!.longitude,
    ];

    if (allLats.isEmpty || allLngs.isEmpty) return;

    final minLat = allLats.reduce(math.min);
    final maxLat = allLats.reduce(math.max);
    final minLng = allLngs.reduce(math.min);
    final maxLng = allLngs.reduce(math.max);

    const pad = 20.0;
    Offset project(double lat, double lng) {
      final dx = maxLng == minLng ? 0.5 : (lng - minLng) / (maxLng - minLng);
      final dy = maxLat == minLat ? 0.5 : 1.0 - ((lat - minLat) / (maxLat - minLat));
      return Offset(
        pad + dx * (size.width - pad * 2),
        pad + dy * (size.height - pad * 2),
      );
    }

    if (alternativeStopPins.length >= 2) {
      final altPath = Path();
      for (var i = 0; i < alternativeStopPins.length; i++) {
        final p = project(alternativeStopPins[i].latitude, alternativeStopPins[i].longitude);
        if (i == 0) {
          altPath.moveTo(p.dx, p.dy);
        } else {
          altPath.lineTo(p.dx, p.dy);
        }
      }
      canvas.drawPath(
        altPath,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3
          ..color = (isDark ? RouteVanaColors.infoAccessibleDark : RouteVanaColors.mobilityBlue)
              .withAlpha(150),
      );
    }

    if (stopPins.length >= 2) {
      final routePath = Path();
      for (var i = 0; i < stopPins.length; i++) {
        final p = project(stopPins[i].latitude, stopPins[i].longitude);
        if (i == 0) {
          routePath.moveTo(p.dx, p.dy);
        } else {
          routePath.lineTo(p.dx, p.dy);
        }
      }
      canvas.drawPath(
        routePath,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 4.5
          ..strokeCap = StrokeCap.round
          ..color = RouteVanaColors.ecoGreen,
      );
    }

    for (final stop in stopPins) {
      final p = project(stop.latitude, stop.longitude);
      canvas.drawCircle(p, 5, Paint()..color = RouteVanaColors.white);
      canvas.drawCircle(
        p,
        5,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.5
          ..color = RouteVanaColors.mobilityBlue,
      );
    }

    if (passengerPosition != null) {
      final p = project(passengerPosition!.latitude, passengerPosition!.longitude);
      canvas.drawCircle(p, 7, Paint()..color = RouteVanaColors.mobilityBlue);
      canvas.drawCircle(p, 3, Paint()..color = RouteVanaColors.white);
    }

    for (final bus in vehicles) {
      final p = project(bus.latitude, bus.longitude);
      canvas.drawCircle(
        p,
        8,
        Paint()..color = bus.isEv ? RouteVanaColors.ecoGreen : RouteVanaColors.trafficModerateDark,
      );
      canvas.drawCircle(
        p,
        8,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.5
          ..color = RouteVanaColors.deepForest,
      );
    }
  }

  @override
  bool shouldRepaint(covariant _TelemetryRoutePainter oldDelegate) =>
      oldDelegate.vehicles != vehicles ||
      oldDelegate.stopPins != stopPins ||
      oldDelegate.passengerPosition != passengerPosition ||
      oldDelegate.isDark != isDark;
}
