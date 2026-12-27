import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

/// 15. Carbon Footprint Dashboard Screen
class CarbonFootprintDashboardScreen extends StatefulWidget {
  const CarbonFootprintDashboardScreen({super.key});

  @override
  State<CarbonFootprintDashboardScreen> createState() =>
      _CarbonFootprintDashboardScreenState();
}

class _CarbonFootprintDashboardScreenState
    extends State<CarbonFootprintDashboardScreen> {
  double _distanceKm = 14.2;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<TransitViewModel>().loadCarbonEstimate(distanceKm: _distanceKm);
    });
  }

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final report = transit.carbonReport;
    final textTheme = Theme.of(context).textTheme;
    final ecoColor = RouteVanaColors.ecoText(context);
    final infoColor = RouteVanaColors.infoText(context);
    final dangerColor = RouteVanaColors.dangerText(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Carbon Footprint Dashboard')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              ProvenanceBadge(
                label: transit.carbonFromBackend
                    ? 'Documented-Factor Estimates (/api/v1/emissions)'
                    : 'Documented-Factor Preview (Offline)',
                tone: transit.carbonFromBackend ? BadgeTone.eco : BadgeTone.info,
              ),
              const ProvenanceBadge(label: 'Not Direct Measurements', tone: BadgeTone.warning),
            ],
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Trip Distance: ${_distanceKm.toStringAsFixed(1)} km',
                    style: textTheme.titleMedium,
                  ),
                  Slider(
                    value: _distanceKm,
                    min: 2.0,
                    max: 40.0,
                    divisions: 19,
                    label: '${_distanceKm.toStringAsFixed(1)} km',
                    onChanged: (v) => setState(() => _distanceKm = v),
                    onChangeEnd: (v) => transit.loadCarbonEstimate(distanceKm: v),
                  ),
                  if (report != null) ...[
                    const SizedBox(height: 6),
                    Text(
                      'Estimated CO2e Avoided (EV Bus vs. Car): ${report.estimatedEmissionsAvoidedKg.toStringAsFixed(2)} kg CO2e',
                      style: textTheme.titleMedium?.copyWith(color: ecoColor),
                    ),
                    const SizedBox(height: 12),
                    ...report.comparisons.map(
                      (c) => ListTile(
                        contentPadding: EdgeInsets.zero,
                        leading: ExcludeSemantics(
                          child: Icon(
                            c.mode == 'electric_bus'
                                ? Icons.electric_bolt
                                : (c.mode == 'petrol_car' ? Icons.directions_car : Icons.directions_bus),
                            color: c.mode == 'electric_bus'
                                ? ecoColor
                                : (c.mode == 'petrol_car' ? dangerColor : infoColor),
                          ),
                        ),
                        title: Text(c.label),
                        subtitle: Text(
                          '${c.estimatedTripEmissionsKg.toStringAsFixed(3)} kg CO2e '
                          '(assumed occupancy ${c.assumedOccupancy.toStringAsFixed(1)})',
                        ),
                      ),
                    ),
                    const Divider(),
                    Text(report.disclosure, style: textTheme.bodyMedium),
                  ] else ...[
                    const SectionHeader(title: 'Estimated Emissions Comparison (14.2 km)'),
                    const SizedBox(height: 12),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: ExcludeSemantics(child: Icon(Icons.electric_bolt, color: ecoColor)),
                      title: const Text('Electric Bus (EV-12)'),
                      subtitle: const Text('Estimated ~0.325 kg CO2e / passenger-trip (22 riders assumed)'),
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: ExcludeSemantics(child: Icon(Icons.directions_bus, color: infoColor)),
                      title: const Text('Diesel City Bus'),
                      subtitle: const Text('Estimated ~0.531 kg CO2e / passenger-trip (22 riders assumed)'),
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: ExcludeSemantics(child: Icon(Icons.directions_car, color: dangerColor)),
                      title: const Text('Private Petrol Car Baseline'),
                      subtitle: const Text('Estimated ~2.024 kg CO2e / trip (1.2 occupants assumed)'),
                    ),
                    const Divider(),
                    Text(
                      'Disclosure: Estimates rely on documented vehicle-km emission factors, grid intensity (0.42 kg/kWh), and assumed occupancy — not direct measurements.',
                      style: textTheme.bodyMedium,
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
