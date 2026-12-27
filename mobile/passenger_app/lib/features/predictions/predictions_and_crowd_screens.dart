import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

/// 8. Bus Arrival Prediction & Traffic Intelligence Screen
class BusArrivalPredictionScreen extends StatefulWidget {
  const BusArrivalPredictionScreen({super.key});

  @override
  State<BusArrivalPredictionScreen> createState() => _BusArrivalPredictionScreenState();
}

class _BusArrivalPredictionScreenState extends State<BusArrivalPredictionScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final transit = context.read<TransitViewModel>();
      await transit.syncTransitCatalog();
      if (mounted) {
        await transit.loadPredictionsAndTraffic();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final pred = transit.arrivalPrediction;
    final trafficList = transit.trafficSegments;
    final textTheme = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Bus Arrival Predictions'),
        actions: [
          IconButton(
            tooltip: 'Refresh predictions',
            onPressed: () => transit.loadPredictionsAndTraffic(),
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
              ProvenanceBadge(
                label: transit.predictionsFromBackend
                    ? 'Experimental LSTM AI (/api/v1/predictions)'
                    : 'Experimental AI UI Shell (Offline Preview)',
                tone: BadgeTone.warning,
              ),
              if (pred?.trainedOnSampleData ?? true)
                const ProvenanceBadge(label: 'Sample-Data Trained Model', tone: BadgeTone.info),
            ],
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: pred != null
                  ? Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('${pred.routeCode} • ${pred.stopName}', style: textTheme.titleLarge),
                        const SizedBox(height: 8),
                        Text(
                          'LSTM Predicted ETA: ${pred.predictedEtaMinutes.toStringAsFixed(1)} min',
                          style: textTheme.titleMedium?.copyWith(color: RouteVanaColors.ecoText(context)),
                        ),
                        Text('Speed-Distance Baseline ETA: ${pred.baselineEtaMinutes.toStringAsFixed(1)} min'),
                        Text('Traffic State: ${pred.trafficLevel} (${pred.trafficDataSource})'),
                        Text('Model Version: ${pred.modelVersion}'),
                        if (pred.maeMinutes != null)
                          Text('Chronological Validation MAE: ${pred.maeMinutes!.toStringAsFixed(2)} min'),
                      ],
                    )
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('EV-12 • Central Station Bay A', style: textTheme.titleLarge),
                        const SizedBox(height: 8),
                        const Text('Schedule Baseline ETA: 6.0 min'),
                        const Text('Traffic State: LOW (Preview)'),
                        const SizedBox(height: 8),
                        Text(
                          'Connect to the FastAPI backend to retrieve live LSTM ETA predictions and baseline comparisons.',
                          style: textTheme.bodyMedium,
                        ),
                      ],
                    ),
            ),
          ),
          if (trafficList.isNotEmpty) ...[
            const SizedBox(height: 20),
            const SectionHeader(title: 'Corridor Traffic Conditions'),
            const SizedBox(height: 8),
            ...trafficList.map(
              (seg) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: ListTile(
                    title: Text('${seg.routeCode} • ${seg.routeName}', style: textTheme.titleMedium),
                    subtitle: Text(
                      'Avg Speed: ${seg.averageSpeedKmh.toStringAsFixed(1)} km/h • '
                      'Delay: +${seg.predictedDelayMinutes.toStringAsFixed(1)} min (${seg.dataSource})',
                    ),
                    trailing: ProvenanceBadge(
                      label: seg.congestionLevel,
                      tone: seg.congestionLevel == 'HEAVY'
                          ? BadgeTone.danger
                          : (seg.congestionLevel == 'MODERATE' ? BadgeTone.warning : BadgeTone.eco),
                    ),
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// 10. Seat / Crowd Availability Screen
class SeatCrowdAvailabilityScreen extends StatelessWidget {
  const SeatCrowdAvailabilityScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final vehicles = [
      (code: 'EV-12 (Bus #104)', load: 'Moderate • ~22/45 seats occupied', color: RouteVanaColors.warningText(context)),
      (code: 'EV-22 (Bus #209)', load: 'Low • ~11/45 seats occupied', color: RouteVanaColors.ecoText(context)),
      (code: 'R-04 (Bus #087)', load: 'High • Standing room only', color: RouteVanaColors.dangerText(context)),
    ];

    return Scaffold(
      appBar: AppBar(title: const Text('Seat & Crowd Availability')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Align(
            alignment: Alignment.centerLeft,
            child: ProvenanceBadge(label: 'Estimated Preview (Live Counts in Phase 5-6)'),
          ),
          const SizedBox(height: 12),
          ...vehicles.map(
            (v) => Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Card(
                child: ListTile(
                  leading: ExcludeSemantics(child: Icon(Icons.groups, color: v.color)),
                  title: Text(v.code, style: textTheme.titleMedium),
                  subtitle: Text(v.load),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
