import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/routevana_mark.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';

/// 4. Home Dashboard — Prioritizes:
/// 1. Welcome & current location, 2. Search destination, 3. Nearby buses,
/// 4. Live tracking, 5. Estimated arrival times, 6. Quick ticket access, 7. Eco-points balance.
class HomeDashboardScreen extends StatelessWidget {
  const HomeDashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final session = context.watch<SessionViewModel>();
    final transit = context.watch<TransitViewModel>();
    final ticketing = context.watch<TicketingViewModel>();
    final textTheme = Theme.of(context).textTheme;
    final userName = session.profile?.fullName ?? 'Commuter';
    final ecoColor = RouteVanaColors.ecoText(context);
    final infoColor = RouteVanaColors.infoText(context);

    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            // 1. Welcome & current location
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const RouteVanaMark(size: 28, decorative: true),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Semantics(
                              header: true,
                              child: Text(
                                'Hi, $userName',
                                style: textTheme.headlineSmall,
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Row(
                        children: [
                          ExcludeSemantics(
                            child: Icon(Icons.my_location, size: 16, color: ecoColor),
                          ),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(
                              'Near Central Station Bay A (Preview)',
                              style: textTheme.bodyMedium,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
                IconButton(
                  tooltip: 'Notifications',
                  onPressed: () => context.push(AppRoutes.notifications),
                  icon: const Icon(Icons.notifications_outlined),
                ),
              ],
            ),
            const SizedBox(height: 16),

            // 2. Search destination
            Semantics(
              button: true,
              label: 'Search destination, route, or stop',
              excludeSemantics: true,
              child: InkWell(
                borderRadius: BorderRadius.circular(14),
                onTap: () => context.go(AppRoutes.routes),
                child: Container(
                  constraints: const BoxConstraints(minHeight: 48),
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                  decoration: BoxDecoration(
                    color: Theme.of(context).cardTheme.color,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: Theme.of(context).colorScheme.outline),
                  ),
                  child: Row(
                    children: [
                      Icon(Icons.search, color: ecoColor),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          'Search destination, route, or stop...',
                          style: textTheme.bodyMedium,
                        ),
                      ),
                      const Icon(Icons.tune, size: 20),
                    ],
                  ),
                ),
              ),
            ),
            const SizedBox(height: 18),

            // 6 & 7. Quick ticket access + Eco-points balance
            Row(
              children: [
                Expanded(
                  child: Card(
                    child: MergeSemantics(
                      child: Semantics(
                        button: true,
                        child: InkWell(
                          onTap: () => context.go(AppRoutes.tickets),
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                ExcludeSemantics(
                                  child: Icon(Icons.qr_code_2, color: infoColor),
                                ),
                                const SizedBox(height: 8),
                                Text('Quick Ticket', style: textTheme.titleMedium),
                                Text('${ticketing.tickets.length} active pass', style: textTheme.bodyMedium),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Card(
                    child: MergeSemantics(
                      child: Semantics(
                        button: true,
                        child: InkWell(
                          onTap: () => context.push(AppRoutes.rewards),
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                ExcludeSemantics(
                                  child: Icon(Icons.eco, color: ecoColor),
                                ),
                                const SizedBox(height: 8),
                                Text('${ticketing.ecoPointsBalance} Eco-Points', style: textTheme.titleMedium),
                                Text('Tap for rewards', style: textTheme.bodyMedium),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 18),

            // 4. Live tracking primary CTA
            Card(
              color: RouteVanaColors.deepForest,
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Live Bus Tracking',
                            style: textTheme.titleLarge?.copyWith(color: RouteVanaColors.white),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            'View active EV & city buses, next stop, and occupancy.',
                            style: textTheme.bodyMedium?.copyWith(color: RouteVanaColors.mutedDark),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 12),
                    Semantics(
                      label: 'Track live buses',
                      child: FilledButton(
                        onPressed: () => context.push(AppRoutes.tracking),
                        child: const Text('Track'),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),

            // 3 & 5. Nearby buses & Estimated arrival times
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              children: [
                const SectionHeader(title: 'Nearby Buses & ETAs'),
                TextButton(
                  onPressed: () => context.push(AppRoutes.predictions),
                  child: const Text('All ETAs'),
                ),
              ],
            ),
            const SizedBox(height: 8),
            ...transit.filteredRoutes.take(2).map(
              (route) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: ListTile(
                    contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                    leading: CircleAvatar(
                      backgroundColor: route.isEvPreferred
                          ? ecoColor.withAlpha(32)
                          : infoColor.withAlpha(32),
                      child: Text(
                        route.routeCode,
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: route.isEvPreferred ? ecoColor : infoColor,
                        ),
                      ),
                    ),
                    title: Text(route.name, style: textTheme.titleMedium),
                    subtitle: Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('${route.origin} → ${route.destination} • ~${route.durationMin} min'),
                          const SizedBox(height: 6),
                          const ProvenanceBadge(label: 'Preview ETA'),
                        ],
                      ),
                    ),
                    trailing: const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                    onTap: () => context.go('${AppRoutes.routes}/${route.id}'),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 12,
              children: [
                ActionChip(
                  avatar: const Icon(Icons.location_on_outlined, size: 18),
                  label: const Text('Nearby Stops'),
                  onPressed: () => context.push(AppRoutes.nearbyStops),
                ),
                ActionChip(
                  avatar: const Icon(Icons.groups_outlined, size: 18),
                  label: const Text('Crowd Check'),
                  onPressed: () => context.push(AppRoutes.crowd),
                ),
                ActionChip(
                  avatar: const Icon(Icons.co2, size: 18),
                  label: const Text('Carbon Impact'),
                  onPressed: () => context.push(AppRoutes.sustainability),
                ),
                ActionChip(
                  avatar: const Icon(Icons.offline_pin_outlined, size: 18),
                  label: const Text('Offline Pack'),
                  onPressed: () => context.push(AppRoutes.offline),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
