import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/models/domain_models.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';
import 'package:routevana_passenger/services/offline_travel_service.dart';

/// 11. QR Ticket Booking Screen
class QrTicketBookingScreen extends StatefulWidget {
  const QrTicketBookingScreen({super.key, this.initialRouteId});

  final String? initialRouteId;

  @override
  State<QrTicketBookingScreen> createState() => _QrTicketBookingScreenState();
}

class _QrTicketBookingScreenState extends State<QrTicketBookingScreen> {
  late TransitRoute _selectedRoute;
  late String _originStop;
  late String _destinationStop;

  @override
  void initState() {
    super.initState();
    _selectedRoute = OfflineTravelService.sampleRoutes.firstWhere(
      (r) => r.id == widget.initialRouteId,
      orElse: () => OfflineTravelService.sampleRoutes.first,
    );
    _originStop = _selectedRoute.stops.first;
    _destinationStop = _selectedRoute.stops.last;
  }

  void _onRouteChanged(TransitRoute route) {
    setState(() {
      _selectedRoute = route;
      _originStop = route.stops.first;
      _destinationStop = route.stops.last;
    });
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    final canBook = _originStop != _destinationStop;
    final ecoColor = RouteVanaColors.ecoText(context);
    final dangerColor = RouteVanaColors.dangerText(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Book QR Ticket')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const Align(
            alignment: Alignment.centerLeft,
            child: ProvenanceBadge(
              label: 'Sandbox Preview — No Card Details Stored',
              tone: BadgeTone.warning,
            ),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<TransitRoute>(
            isExpanded: true,
            initialValue: _selectedRoute,
            decoration: const InputDecoration(labelText: 'Select Route'),
            items: OfflineTravelService.sampleRoutes
                .map(
                  (r) => DropdownMenuItem<TransitRoute>(
                    value: r,
                    child: Text('${r.routeCode} — ${r.name}', overflow: TextOverflow.ellipsis),
                  ),
                )
                .toList(),
            onChanged: (value) {
              if (value != null) _onRouteChanged(value);
            },
          ),
          const SizedBox(height: 14),
          DropdownButtonFormField<String>(
            key: ValueKey<String>('origin_$_originStop'),
            isExpanded: true,
            initialValue: _originStop,
            decoration: const InputDecoration(labelText: 'Boarding Stop'),
            items: _selectedRoute.stops
                .map((s) => DropdownMenuItem<String>(value: s, child: Text(s, overflow: TextOverflow.ellipsis)))
                .toList(),
            onChanged: (value) {
              if (value != null) setState(() => _originStop = value);
            },
          ),
          const SizedBox(height: 14),
          DropdownButtonFormField<String>(
            key: ValueKey<String>('dest_$_destinationStop'),
            isExpanded: true,
            initialValue: _destinationStop,
            decoration: const InputDecoration(labelText: 'Destination Stop'),
            items: _selectedRoute.stops
                .map((s) => DropdownMenuItem<String>(value: s, child: Text(s, overflow: TextOverflow.ellipsis)))
                .toList(),
            onChanged: (value) {
              if (value != null) setState(() => _destinationStop = value);
            },
          ),
          const SizedBox(height: 20),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Fare Summary', style: textTheme.titleLarge),
                  const SizedBox(height: 8),
                  Text('Route: ${_selectedRoute.routeCode}'),
                  Text('Journey: $_originStop → $_destinationStop'),
                  const SizedBox(height: 6),
                  Text(
                    'Total Fare: \$${_selectedRoute.baseFare.toStringAsFixed(2)} (Sandbox)',
                    style: textTheme.titleMedium?.copyWith(color: ecoColor),
                  ),
                ],
              ),
            ),
          ),
          if (!canBook) ...[
            const SizedBox(height: 10),
            Semantics(
              liveRegion: true,
              child: Row(
                children: [
                  Icon(Icons.error_outline, size: 18, color: dangerColor),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Boarding and destination stops must be different.',
                      style: TextStyle(color: dangerColor, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 20),
          FilledButton.icon(
            key: const Key('confirm_sandbox_booking_btn'),
            onPressed: !canBook
                ? null
                : () async {
                    final session = context.read<SessionViewModel>();
                    final ticketing = context.read<TicketingViewModel>();
                    await ticketing.purchaseTicket(
                      route: _selectedRoute,
                      originStop: _originStop,
                      destinationStop: _destinationStop,
                      originStopId: 'st-1',
                      destinationStopId: 'st-2',
                      bearerToken: session.bearerToken,
                    );
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Sandbox QR ticket issued to wallet')),
                      );
                      context.go(AppRoutes.tickets);
                    }
                  },
            icon: const Icon(Icons.qr_code_2),
            label: const Text('Issue Sandbox Ticket'),
          ),
        ],
      ),
    );
  }
}

/// 12. Digital Ticket Wallet Screen
class DigitalTicketWalletScreen extends StatelessWidget {
  const DigitalTicketWalletScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final tickets = context.watch<TicketingViewModel>().tickets;
    final textTheme = Theme.of(context).textTheme;

    return FocusTraversalGroup(
      policy: OrderedTraversalPolicy(),
      child: Scaffold(
        appBar: AppBar(
          title: const Text('Digital Ticket Wallet'),
          actions: [
            IconButton(
              tooltip: 'Payment History',
              onPressed: () => context.push(AppRoutes.payments),
              icon: const Icon(Icons.receipt_long_outlined),
            ),
          ],
        ),
        floatingActionButton: FocusTraversalOrder(
          order: const NumericFocusOrder(2),
          child: FloatingActionButton.extended(
            onPressed: () => context.push(AppRoutes.bookTicket),
            icon: const Icon(Icons.add),
            label: const Text('Book Ticket'),
          ),
        ),
        body: FocusTraversalOrder(
          order: const NumericFocusOrder(1),
          child: tickets.isEmpty
              ? RouteVanaEmptyView(
                  icon: Icons.confirmation_number_outlined,
                  title: 'No digital tickets yet',
                  subtitle: 'Book a route ticket to store your signed QR pass offline.',
                  actionLabel: 'Book Ticket',
                  onAction: () => context.push(AppRoutes.bookTicket),
                )
              : ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
                  itemCount: tickets.length,
                  separatorBuilder: (_, __) => const SizedBox(height: 12),
                  itemBuilder: (context, idx) {
                    final ticket = tickets[idx];
                    return Card(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Wrap(
                              alignment: WrapAlignment.spaceBetween,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              spacing: 8,
                              runSpacing: 6,
                              children: [
                                Text(ticket.routeCode, style: textTheme.titleLarge),
                                ProvenanceBadge(
                                  label: ticket.isSandbox ? 'SANDBOX • ${ticket.status}' : ticket.status,
                                  tone: BadgeTone.eco,
                                ),
                              ],
                            ),
                            const SizedBox(height: 6),
                            Text('${ticket.originStop} → ${ticket.destinationStop}', style: textTheme.titleMedium),
                            const SizedBox(height: 10),
                            Container(
                              width: double.infinity,
                              padding: const EdgeInsets.all(14),
                              decoration: BoxDecoration(
                                color: RouteVanaColors.cloudMist,
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(color: RouteVanaColors.lightBorder),
                              ),
                              child: Row(
                                children: [
                                  Icon(
                                    Icons.qr_code_2,
                                    size: 56,
                                    color: RouteVanaColors.deepForest,
                                    semanticLabel: 'QR code for ticket ${ticket.ticketCode}',
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          ticket.ticketCode,
                                          style: const TextStyle(
                                            fontWeight: FontWeight.w700,
                                            color: RouteVanaColors.deepForest,
                                          ),
                                        ),
                                        const SizedBox(height: 4),
                                        Text(
                                          ticket.expiresAtLabel,
                                          style: const TextStyle(color: RouteVanaColors.mutedLight, fontSize: 12),
                                        ),
                                        Text(
                                          ticket.qrPayload != null
                                              ? 'Signed Payload: ${ticket.qrPayload!.substring(0, ticket.qrPayload!.length > 22 ? 22 : ticket.qrPayload!.length)}...'
                                              : 'Local Sandbox Preview QR',
                                          style: const TextStyle(color: RouteVanaColors.mobilityBlue, fontSize: 12),
                                        ),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
        ),
      ),
    );
  }
}
