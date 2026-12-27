import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

/// 13. Payment History Screen
class PaymentHistoryScreen extends StatelessWidget {
  const PaymentHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final payments = context.watch<TicketingViewModel>().payments;
    final textTheme = Theme.of(context).textTheme;
    final infoColor = RouteVanaColors.infoText(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Payment History')),
      body: payments.isEmpty
          ? const RouteVanaEmptyView(
              icon: Icons.receipt_long_outlined,
              title: 'No payments recorded',
              subtitle: 'Your sandbox and live ticket payments will appear here.',
            )
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: payments.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, idx) {
                final item = payments[idx];
                return Card(
                  child: ListTile(
                    leading: ExcludeSemantics(
                      child: Icon(Icons.payments_outlined, color: infoColor),
                    ),
                    title: Text('${item.reference} • \$${item.amount.toStringAsFixed(2)}', style: textTheme.titleMedium),
                    subtitle: Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('${item.dateLabel} • Refund: ${item.refundStatus}'),
                          const SizedBox(height: 6),
                          ProvenanceBadge(
                            label: item.isSandbox ? 'SANDBOX ${item.status}' : item.status,
                            tone: BadgeTone.eco,
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
    );
  }
}
