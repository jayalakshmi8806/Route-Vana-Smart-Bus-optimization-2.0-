import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

/// 14. Eco-Points Dashboard Screen
class EcoPointsDashboardScreen extends StatefulWidget {
  const EcoPointsDashboardScreen({super.key});

  @override
  State<EcoPointsDashboardScreen> createState() =>
      _EcoPointsDashboardScreenState();
}

class _EcoPointsDashboardScreenState extends State<EcoPointsDashboardScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final token = context.read<SessionViewModel>().bearerToken;
      context.read<TicketingViewModel>().syncRewardsFromBackend(token);
    });
  }

  @override
  Widget build(BuildContext context) {
    final ticketing = context.watch<TicketingViewModel>();
    final session = context.watch<SessionViewModel>();
    final textTheme = Theme.of(context).textTheme;
    final ecoColor = RouteVanaColors.ecoText(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Eco-Points Dashboard')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            color: RouteVanaColors.deepForest,
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Available Balance', style: TextStyle(color: RouteVanaColors.mutedDark)),
                  const SizedBox(height: 6),
                  Text(
                    '${ticketing.ecoPointsBalance} Eco-Points',
                    style: textTheme.displaySmall?.copyWith(color: RouteVanaColors.ecoGreen),
                  ),
                  const SizedBox(height: 10),
                  const Text(
                    'Anti-fraud policy: Eco-Points are earned strictly from verified green transit journeys, never by opening the app.',
                    style: TextStyle(color: RouteVanaColors.white, fontSize: 13),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            runSpacing: 8,
            children: [
              const SectionHeader(title: 'Reward Catalogue'),
              ProvenanceBadge(
                label: ticketing.rewardsFromBackend
                    ? 'Synced (/api/v1/rewards)'
                    : 'Local Preview Catalogue',
                tone: ticketing.rewardsFromBackend ? BadgeTone.eco : BadgeTone.info,
              ),
            ],
          ),
          const SizedBox(height: 10),
          ...ticketing.rewardCatalogue.map(
            (reward) {
              final id = reward['id']?.toString() ?? '';
              final title = reward['title']?.toString() ?? 'Eco Reward';
              final partner = reward['partner_name']?.toString() ?? 'RouteVana Partner';
              final cost = (reward['points_cost'] as num?)?.toInt() ?? 100;
              return Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: ListTile(
                    title: Text(title, style: textTheme.titleMedium),
                    subtitle: Text('$partner • $cost pts'),
                    trailing: FilledButton(
                      onPressed: ticketing.ecoPointsBalance >= cost
                          ? () async {
                              final ok = await ticketing.redeemCatalogReward(
                                rewardId: id,
                                title: title,
                                cost: cost,
                                bearerToken: session.bearerToken,
                              );
                              if (context.mounted) {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  SnackBar(
                                    content: Text(
                                      ok ? 'Redeemed $title' : 'Insufficient points or reward unavailable',
                                    ),
                                  ),
                                );
                              }
                            }
                          : null,
                      child: const Text('Redeem'),
                    ),
                  ),
                ),
              );
            },
          ),
          if (ticketing.redeemedRewards.isNotEmpty) ...[
            const SizedBox(height: 16),
            const SectionHeader(title: 'Recent Redemptions'),
            const SizedBox(height: 8),
            ...ticketing.redeemedRewards.map(
              (r) => ListTile(
                leading: ExcludeSemantics(child: Icon(Icons.card_giftcard, color: ecoColor)),
                title: Text(r),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
