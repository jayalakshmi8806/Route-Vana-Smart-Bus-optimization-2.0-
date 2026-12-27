import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/features/maps/live_map_view.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

/// 5. Live Bus Tracking Screen
class LiveBusTrackingScreen extends StatefulWidget {
  const LiveBusTrackingScreen({super.key});

  @override
  State<LiveBusTrackingScreen> createState() => _LiveBusTrackingScreenState();
}

class _LiveBusTrackingScreenState extends State<LiveBusTrackingScreen> {
  String? _selectedRouteId;
  String? _alternativeRouteId;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final transit = context.read<TransitViewModel>();
      await transit.syncTransitCatalog();
      if (!mounted) return;
      final routes = transit.allRoutes;
      if (routes.isNotEmpty) {
        final primary = _selectedRouteId ?? routes.first.id;
        final alt = routes.length > 1 ? routes[1].id : null;
        setState(() {
          _selectedRouteId = primary;
          _alternativeRouteId = alt;
        });
        await transit.loadLiveTrackingForRoute(primary);
        if (alt != null && mounted) {
          await transit.loadRouteDetail(alt);
        }
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final routes = transit.allRoutes;
    final activeRouteId = _selectedRouteId ?? (routes.isNotEmpty ? routes.first.id : '');
    final selectedRoute = transit.findRouteById(activeRouteId);
    final vehicles = transit.liveVehicles;
    final primaryPins = transit.stopPinsForRoute(activeRouteId);
    final altPins = _alternativeRouteId != null
        ? transit.stopPinsForRoute(_alternativeRouteId!)
        : const <RouteStopPin>[];
    final textTheme = Theme.of(context).textTheme;

    final hasSimulated = vehicles.any((v) => v.isSimulated);
    final trackingSourceLabel = transit.trackingFromBackend
        ? (hasSimulated ? 'Dev GPS Simulator (/api/v1/tracking)' : 'Live Device GPS (/api/v1/tracking)')
        : 'Preview Fallback (Backend Offline)';
    final trackingTone = transit.trackingFromBackend
        ? (hasSimulated ? BadgeTone.warning : BadgeTone.eco)
        : BadgeTone.info;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Live Bus Tracking'),
        actions: [
          IconButton(
            tooltip: 'Show my location',
            onPressed: () => transit.requestPassengerLocation(),
            icon: const Icon(Icons.my_location),
          ),
          IconButton(
            tooltip: 'Refresh live tracking',
            onPressed: activeRouteId.isEmpty
                ? null
                : () => transit.loadLiveTrackingForRoute(activeRouteId),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              ProvenanceBadge(label: trackingSourceLabel, tone: trackingTone),
              if (selectedRoute != null)
                ProvenanceBadge(
                  label: 'Est. Journey: ${selectedRoute.durationMin} min',
                  tone: BadgeTone.info,
                ),
            ],
          ),
          if (transit.locationNotice != null) ...[
            const SizedBox(height: 8),
            Text(transit.locationNotice!, style: textTheme.bodyMedium),
          ],
          const SizedBox(height: 14),
          if (routes.isNotEmpty)
            DropdownButtonFormField<String>(
              key: ValueKey<String>('track_route_$activeRouteId'),
              isExpanded: true,
              initialValue: activeRouteId,
              decoration: const InputDecoration(labelText: 'Selected Route'),
              items: routes
                  .map(
                    (r) => DropdownMenuItem<String>(
                      value: r.id,
                      child: Text('${r.routeCode} — ${r.name}', overflow: TextOverflow.ellipsis),
                    ),
                  )
                  .toList(),
              onChanged: (value) async {
                if (value == null) return;
                setState(() => _selectedRouteId = value);
                await transit.loadLiveTrackingForRoute(value);
              },
            ),
          const SizedBox(height: 14),
          LiveMapView(
            vehicles: vehicles,
            stopPins: primaryPins,
            alternativeStopPins: altPins,
            passengerPosition: transit.passengerPosition,
          ),
          const SizedBox(height: 18),
          const SectionHeader(title: 'Tracked Vehicles'),
          const SizedBox(height: 8),
          if (vehicles.isEmpty)
            const RouteVanaEmptyView(
              icon: Icons.directions_bus_outlined,
              title: 'No active buses reporting',
              subtitle: 'Vehicles appear once a driver or dev simulator sends GPS coordinates.',
            )
          else
            ...vehicles.map(
              (bus) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Wrap(
                          alignment: WrapAlignment.spaceBetween,
                          spacing: 8,
                          runSpacing: 6,
                          children: [
                            Text(
                              '${bus.busCode ?? bus.vehicleId} (${bus.isEv ? 'EV' : 'Bus'})',
                              style: textTheme.titleLarge,
                            ),
                            ProvenanceBadge(
                              label: bus.isSimulated ? 'SIMULATED GPS' : 'LIVE DEVICE GPS',
                              tone: bus.isSimulated ? BadgeTone.warning : BadgeTone.eco,
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Text('Next Stop: ${bus.nextStopName ?? 'Calculating...'}'),
                        Text(
                          'Speed: ${bus.speedKmh.toStringAsFixed(1)} km/h • '
                          'ETA to Next Stop: ${bus.estimatedEtaMinutes != null ? '${bus.estimatedEtaMinutes!.toStringAsFixed(1)} min' : 'N/A'}',
                        ),
                        Text('Availability / Crowd: ${bus.occupancyLevel} (Capacity ${bus.capacity})'),
                        const SizedBox(height: 8),
                        LinearProgressIndicator(
                          value: (bus.routeProgressPct / 100.0).clamp(0.0, 1.0),
                          color: RouteVanaColors.ecoGreen,
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Route Progress: ${bus.routeProgressPct.toStringAsFixed(1)}%',
                          style: textTheme.bodyMedium,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// 9. Nearby Bus Stops Screen
class NearbyBusStopsScreen extends StatefulWidget {
  const NearbyBusStopsScreen({super.key});

  @override
  State<NearbyBusStopsScreen> createState() => _NearbyBusStopsScreenState();
}

class _NearbyBusStopsScreenState extends State<NearbyBusStopsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<TransitViewModel>().syncTransitCatalog();
    });
  }

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final stops = transit.nearbyStops;
    final textTheme = Theme.of(context).textTheme;

    final (String sourceLabel, BadgeTone sourceTone) = switch (transit.dataSourceStatus) {
      DataSourceStatus.backendSynced => ('Backend Synced (/api/v1/stops/nearby)', BadgeTone.eco),
      DataSourceStatus.offlineCached => ('Offline Cached Stops', BadgeTone.info),
      DataSourceStatus.previewFallback => ('Sample Stop Proximity (Offline)', BadgeTone.warning),
    };

    return Scaffold(
      appBar: AppBar(
        title: const Text('Nearby Bus Stops'),
        actions: [
          IconButton(
            tooltip: 'Use my GPS location',
            onPressed: () => transit.requestPassengerLocation(),
            icon: const Icon(Icons.my_location),
          ),
          IconButton(
            tooltip: 'Refresh nearby stops',
            onPressed: transit.isLoading ? null : () => transit.syncTransitCatalog(),
            icon: const Icon(Icons.sync),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: ProvenanceBadge(label: sourceLabel, tone: sourceTone),
          ),
          const SizedBox(height: 12),
          ...stops.map(
            (stop) => Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Wrap(
                        alignment: WrapAlignment.spaceBetween,
                        spacing: 8,
                        children: [
                          Text('${stop.stopCode} • ${stop.name}', style: textTheme.titleMedium),
                          Text('${stop.distanceMeters} m', style: textTheme.labelLarge),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        stop.wheelchairAccessible ? 'Wheelchair accessible' : 'Standard curb access',
                        style: textTheme.bodyMedium,
                      ),
                      if (stop.nextArrivals.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: stop.nextArrivals.map((eta) => Chip(label: Text(eta))).toList(),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
