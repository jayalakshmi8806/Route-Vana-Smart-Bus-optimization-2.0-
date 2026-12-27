import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';

/// 6. Search Routes Screen
class SearchRoutesScreen extends StatefulWidget {
  const SearchRoutesScreen({super.key});

  @override
  State<SearchRoutesScreen> createState() => _SearchRoutesScreenState();
}

class _SearchRoutesScreenState extends State<SearchRoutesScreen> {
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
    final routes = transit.filteredRoutes;
    final textTheme = Theme.of(context).textTheme;
    final ecoColor = RouteVanaColors.ecoText(context);

    final (String sourceLabel, BadgeTone sourceTone) = switch (transit.dataSourceStatus) {
      DataSourceStatus.backendSynced => ('Backend Synced (/api/v1)', BadgeTone.eco),
      DataSourceStatus.offlineCached => ('Offline Cached', BadgeTone.info),
      DataSourceStatus.previewFallback => ('Preview Catalog (Offline)', BadgeTone.warning),
    };

    return Scaffold(
      appBar: AppBar(
        title: const Text('Search Routes'),
        actions: [
          IconButton(
            tooltip: 'Sync routes from backend',
            onPressed: transit.isLoading ? null : () => transit.syncTransitCatalog(),
            icon: const Icon(Icons.sync),
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextField(
              key: const Key('search_routes_input'),
              onChanged: transit.setSearchQuery,
              decoration: const InputDecoration(
                labelText: 'Search routes',
                hintText: 'Search by route code, origin, or destination',
                prefixIcon: Icon(Icons.search),
              ),
            ),
            const SizedBox(height: 12),
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              runSpacing: 8,
              children: [
                FilterChip(
                  label: const Text('EV Priority Only'),
                  selected: transit.evOnly,
                  onSelected: transit.setEvOnly,
                ),
                ActionChip(
                  key: const Key('smart_optimize_routes_btn'),
                  avatar: const Icon(Icons.alt_route, size: 18),
                  label: const Text('Smart Alternatives'),
                  onPressed: transit.nearbyStops.length >= 2
                      ? () => transit.recommendOptimalRoutes(
                            originStopId: transit.nearbyStops.first.id,
                            destinationStopId: transit.nearbyStops.last.id,
                            priority: transit.evOnly ? 'greenest' : 'balanced',
                          )
                      : null,
                ),
                ProvenanceBadge(label: sourceLabel, tone: sourceTone),
              ],
            ),
            if (transit.optimizedRecommendations.isNotEmpty) ...[
              const SizedBox(height: 10),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const SectionHeader(title: 'Optimized Alternatives (A* Search)'),
                      const SizedBox(height: 6),
                      ...transit.optimizedRecommendations.take(2).map(
                            (opt) => Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    '#${opt.rank} ${opt.routeCodes.join(" → ")} • ${opt.totalTimeMin.toStringAsFixed(0)} min • ${opt.estimatedEmissionsKg.toStringAsFixed(2)} kg CO2e',
                                    style: textTheme.titleMedium,
                                  ),
                                  if (opt.explanations.isNotEmpty)
                                    Text(opt.explanations.first, style: textTheme.bodyMedium),
                                ],
                              ),
                            ),
                          ),
                    ],
                  ),
                ),
              ),
            ],
            const SizedBox(height: 12),
            Expanded(
              child: routes.isEmpty
                  ? RouteVanaEmptyView(
                      icon: Icons.directions_bus_outlined,
                      title: 'No matching routes',
                      subtitle: 'Try clearing your search filter or disabling EV-only mode.',
                      actionLabel: 'Reset Filters',
                      onAction: () {
                        transit.setSearchQuery('');
                        transit.setEvOnly(false);
                      },
                    )
                  : ListView.separated(
                      itemCount: routes.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 10),
                      itemBuilder: (context, idx) {
                        final route = routes[idx];
                        return Card(
                          child: ListTile(
                            contentPadding: const EdgeInsets.all(14),
                            title: Text('${route.routeCode} • ${route.name}', style: textTheme.titleMedium),
                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 6),
                              child: Text(
                                '${route.distanceKm} km • ${route.durationMin} min • Fare \$${route.baseFare.toStringAsFixed(2)}',
                              ),
                            ),
                            trailing: route.isEvPreferred
                                ? Icon(
                                    Icons.electric_bolt,
                                    color: ecoColor,
                                    semanticLabel: 'EV preferred route',
                                  )
                                : const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                            onTap: () => context.go('${AppRoutes.routes}/${route.id}'),
                          ),
                        );
                      },
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

/// 7. Route Details Screen
class RouteDetailsScreen extends StatefulWidget {
  const RouteDetailsScreen({super.key, required this.routeId});

  final String routeId;

  @override
  State<RouteDetailsScreen> createState() => _RouteDetailsScreenState();
}

class _RouteDetailsScreenState extends State<RouteDetailsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<TransitViewModel>().loadRouteDetail(widget.routeId);
    });
  }

  @override
  Widget build(BuildContext context) {
    final route = context.watch<TransitViewModel>().findRouteById(widget.routeId);
    if (route == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Route Details')),
        body: RouteVanaEmptyView(
          icon: Icons.route_outlined,
          title: 'Route not found',
          subtitle: 'The requested route (${widget.routeId}) is not in the catalog.',
          actionLabel: 'Back to Routes',
          onAction: () => context.go(AppRoutes.routes),
        ),
      );
    }

    final textTheme = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: Text('Route ${route.routeCode}')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      ProvenanceBadge(
                        label: route.isEvPreferred ? 'EV Prioritized' : 'Standard Transit',
                        tone: route.isEvPreferred ? BadgeTone.eco : BadgeTone.info,
                      ),
                      ProvenanceBadge(
                        label: route.isSampleData ? 'Preview Schedule' : 'Backend Schedule',
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Text(route.name, style: textTheme.headlineSmall),
                  const SizedBox(height: 6),
                  Text('${route.origin} → ${route.destination}', style: textTheme.bodyMedium),
                  const SizedBox(height: 12),
                  Text(
                    'Distance: ${route.distanceKm} km  •  Est. Duration: ${route.durationMin} min  •  Base Fare: \$${route.baseFare.toStringAsFixed(2)}',
                    style: textTheme.bodyLarge,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          const SectionHeader(title: 'Ordered Bus Stops'),
          const SizedBox(height: 8),
          ...route.stops.asMap().entries.map(
                (entry) => MergeSemantics(
                  child: ListTile(
                    leading: ExcludeSemantics(
                      child: CircleAvatar(
                        radius: 14,
                        backgroundColor: RouteVanaColors.ecoGreen,
                        child: Text(
                          '${entry.key + 1}',
                          style: const TextStyle(
                            color: RouteVanaColors.deepForest,
                            fontWeight: FontWeight.w700,
                            fontSize: 12,
                          ),
                        ),
                      ),
                    ),
                    title: Text('Stop ${entry.key + 1}: ${entry.value}'),
                  ),
                ),
              ),
          const SizedBox(height: 16),
          const SectionHeader(title: 'Upcoming Departures'),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: route.scheduleTimes.isEmpty
                ? const [Chip(label: Text('No departures scheduled'))]
                : route.scheduleTimes.map((t) => Chip(label: Text(t))).toList(),
          ),
          const SizedBox(height: 24),
          FilledButton.icon(
            onPressed: () => context.push('${AppRoutes.bookTicket}?routeId=${route.id}'),
            icon: const Icon(Icons.qr_code_2),
            label: const Text('Book QR Ticket'),
          ),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            onPressed: () => context.push(AppRoutes.tracking),
            icon: const Icon(Icons.map_outlined),
            label: const Text('Open Live Tracking'),
          ),
        ],
      ),
    );
  }
}
