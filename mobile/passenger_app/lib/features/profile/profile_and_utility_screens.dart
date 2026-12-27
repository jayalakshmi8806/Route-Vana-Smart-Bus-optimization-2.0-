import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';

/// 16. User Profile Screen
class UserProfileScreen extends StatefulWidget {
  const UserProfileScreen({super.key});

  @override
  State<UserProfileScreen> createState() => _UserProfileScreenState();
}

class _UserProfileScreenState extends State<UserProfileScreen> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameController;
  String _language = 'en';

  @override
  void initState() {
    super.initState();
    final profile = context.read<SessionViewModel>().profile;
    _nameController = TextEditingController(text: profile?.fullName ?? '');
    _language = profile?.preferredLanguage ?? 'en';
  }

  @override
  void dispose() {
    _nameController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<SessionViewModel>();
    final themeVm = context.watch<ThemeViewModel>();
    final profile = session.profile;

    return Scaffold(
      appBar: AppBar(title: const Text('Profile & Settings')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  ProvenanceBadge(
                    label: (profile?.isBackendSynced ?? false)
                        ? 'Synced with /api/v1/users/me'
                        : 'Local Preview Session',
                    tone: (profile?.isBackendSynced ?? false) ? BadgeTone.eco : BadgeTone.info,
                  ),
                  const SizedBox(height: 12),
                  Form(
                    key: _formKey,
                    child: Column(
                      children: [
                        TextFormField(
                          controller: _nameController,
                          autofillHints: const <String>[AutofillHints.name],
                          decoration: const InputDecoration(labelText: 'Full Name'),
                          validator: (v) => (v == null || v.trim().length < 2)
                              ? 'Name must be at least 2 characters'
                              : null,
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<String>(
                          isExpanded: true,
                          initialValue: _language,
                          decoration: const InputDecoration(labelText: 'Preferred Language'),
                          items: const [
                            DropdownMenuItem(value: 'en', child: Text('English')),
                            DropdownMenuItem(value: 'es', child: Text('Spanish')),
                            DropdownMenuItem(value: 'hi', child: Text('Hindi')),
                          ],
                          onChanged: (v) {
                            if (v != null) setState(() => _language = v);
                          },
                        ),
                        const SizedBox(height: 14),
                        SizedBox(
                          width: double.infinity,
                          child: FilledButton(
                            onPressed: () async {
                              if (!(_formKey.currentState?.validate() ?? false)) return;
                              await session.updateProfile(
                                fullName: _nameController.text.trim(),
                                preferredLanguage: _language,
                              );
                              if (context.mounted) {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(content: Text('Profile preferences saved')),
                                );
                              }
                            },
                            child: const Text('Save Profile'),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
          Card(
            child: Column(
              children: [
                SwitchListTile(
                  key: const Key('dark_mode_switch'),
                  title: const Text('Dark Theme (Deep Forest)'),
                  subtitle: const Text('Switch between Cloud Mist light and Deep Forest dark'),
                  value: themeVm.isDark,
                  onChanged: themeVm.toggleTheme,
                ),
                const Divider(height: 1),
                ListTile(
                  leading: const ExcludeSemantics(child: Icon(Icons.history)),
                  title: const Text('Travel History'),
                  trailing: const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                  onTap: () => context.push(AppRoutes.history),
                ),
                ListTile(
                  leading: const ExcludeSemantics(child: Icon(Icons.notifications_outlined)),
                  title: const Text('Notifications'),
                  trailing: const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                  onTap: () => context.push(AppRoutes.notifications),
                ),
                ListTile(
                  leading: const ExcludeSemantics(child: Icon(Icons.offline_pin_outlined)),
                  title: const Text('Offline Travel Information'),
                  trailing: const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                  onTap: () => context.push(AppRoutes.offline),
                ),
                ListTile(
                  leading: const ExcludeSemantics(child: Icon(Icons.help_outline)),
                  title: const Text('Help & Support'),
                  trailing: const ExcludeSemantics(child: Icon(Icons.chevron_right)),
                  onTap: () => context.push(AppRoutes.support),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: session.signOut,
            icon: const Icon(Icons.logout),
            label: const Text('Sign Out'),
          ),
        ],
      ),
    );
  }
}

/// 17. Travel History Screen
class TravelHistoryScreen extends StatelessWidget {
  const TravelHistoryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final ecoColor = RouteVanaColors.ecoText(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Travel History')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Align(
            alignment: Alignment.centerLeft,
            child: ProvenanceBadge(label: 'Sample Journey Log (Backend Sync in Phase 9-10)'),
          ),
          const SizedBox(height: 12),
          Card(
            child: ListTile(
              leading: ExcludeSemantics(child: Icon(Icons.directions_bus, color: ecoColor)),
              title: const Text('EV-12 • Central Station → Green Tech Park'),
              subtitle: const Text('14.2 km • Estimated ~2.35 kg CO2e avoided • Completed'),
            ),
          ),
        ],
      ),
    );
  }
}

/// 18. Notifications Screen
class NotificationsScreen extends StatelessWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final items = transit.notifications;
    final ecoColor = RouteVanaColors.ecoText(context);
    final mutedColor = RouteVanaColors.mutedText(context);

    return Scaffold(
      appBar: AppBar(title: const Text('Notifications')),
      body: items.isEmpty
          ? const RouteVanaEmptyView(
              icon: Icons.notifications_none,
              title: 'All caught up',
              subtitle: 'Transit alerts and ticket updates will appear here.',
            )
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: items.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, idx) {
                final item = items[idx];
                final statusLabel = item.isRead ? 'Read' : 'Unread';
                return Card(
                  child: Semantics(
                    button: true,
                    hint: item.isRead ? null : 'Tap to mark notification as read',
                    child: ListTile(
                      leading: ExcludeSemantics(
                        child: Icon(
                          item.isRead ? Icons.mark_email_read_outlined : Icons.notifications_active,
                          color: item.isRead ? mutedColor : ecoColor,
                        ),
                      ),
                      title: Text(item.title),
                      subtitle: Text('${item.body}\n${item.timeLabel} • $statusLabel'),
                      isThreeLine: true,
                      onTap: () => transit.markNotificationRead(item.id),
                    ),
                  ),
                );
              },
            ),
    );
  }
}

/// 19. Offline Travel Information Screen
class OfflineTravelInfoScreen extends StatefulWidget {
  const OfflineTravelInfoScreen({super.key});

  @override
  State<OfflineTravelInfoScreen> createState() => _OfflineTravelInfoScreenState();
}

class _OfflineTravelInfoScreenState extends State<OfflineTravelInfoScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final tickets = context.read<TicketingViewModel>().tickets;
      context.read<TransitViewModel>().loadOfflinePack(tickets);
    });
  }

  @override
  Widget build(BuildContext context) {
    final transit = context.watch<TransitViewModel>();
    final tickets = context.watch<TicketingViewModel>().tickets;
    final snapshot = transit.offlineSnapshot;
    final textTheme = Theme.of(context).textTheme;
    final infoColor = RouteVanaColors.infoText(context);
    final ecoColor = RouteVanaColors.ecoText(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Offline Travel Information'),
        actions: [
          IconButton(
            tooltip: 'Sync now',
            onPressed: () => transit.refreshOfflineSync(tickets),
            icon: const Icon(Icons.sync),
          ),
        ],
      ),
      body: transit.isLoading && snapshot == null
          ? const RouteVanaLoadingView(message: 'Loading cached offline pack...')
          : transit.errorMessage != null && snapshot == null
              ? RouteVanaErrorView(
                  message: transit.errorMessage!,
                  onRetry: () => transit.loadOfflinePack(tickets),
                )
              : snapshot == null
                  ? const RouteVanaEmptyView(
                      icon: Icons.cloud_off,
                      title: 'No offline travel data',
                      subtitle: 'Connect once to download routes, stops, and schedules.',
                    )
                  : ListView(
                      padding: const EdgeInsets.all(20),
                      children: [
                        Card(
                          color: infoColor.withAlpha(24),
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('Offline Cache Active', style: textTheme.titleMedium),
                                const SizedBox(height: 4),
                                Text('Last updated: ${snapshot.lastUpdatedIso}', style: textTheme.bodyMedium),
                                const SizedBox(height: 4),
                                const Text(
                                  'Live bus GPS tracking and live LSTM arrival predictions are unavailable offline.',
                                  style: TextStyle(fontSize: 13),
                                ),
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        const SectionHeader(title: 'Saved Routes & Last-Known Schedules'),
                        const SizedBox(height: 8),
                        ...snapshot.savedRoutes.map(
                          (r) => Padding(
                            padding: const EdgeInsets.only(bottom: 8),
                            child: Card(
                              child: ListTile(
                                title: Text('${r.routeCode} • ${r.name}'),
                                subtitle: Text('Departures: ${r.scheduleTimes.join(', ')}'),
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        const SectionHeader(title: 'Saved Bus Stops'),
                        const SizedBox(height: 8),
                        ...snapshot.savedStops.map(
                          (s) => Padding(
                            padding: const EdgeInsets.only(bottom: 8),
                            child: Card(
                              child: ListTile(
                                title: Text('${s.stopCode} • ${s.name}'),
                                subtitle: Text(s.wheelchairAccessible ? 'Step-free stop' : 'Standard stop'),
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        const SectionHeader(title: 'Travel Instructions'),
                        const SizedBox(height: 8),
                        ...snapshot.travelInstructions.map(
                          (instr) => ListTile(
                            leading: ExcludeSemantics(child: Icon(Icons.check_circle_outline, color: ecoColor)),
                            title: Text(instr),
                          ),
                        ),
                      ],
                    ),
    );
  }
}

/// 20. Help and Support Screen
class HelpSupportScreen extends StatefulWidget {
  const HelpSupportScreen({super.key});

  @override
  State<HelpSupportScreen> createState() => _HelpSupportScreenState();
}

class _HelpSupportScreenState extends State<HelpSupportScreen> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _messageController = TextEditingController();
  String _topic = 'Ticketing & QR';

  @override
  void dispose() {
    _messageController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Help & Support')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          const SectionHeader(title: 'Frequently Asked Questions'),
          const SizedBox(height: 8),
          const ExpansionTile(
            title: Text('Why do I see Preview or Experimental badges?'),
            children: [
              Padding(
                padding: EdgeInsets.all(14),
                child: Text(
                  'RouteVana clearly labels simulated GPS data, experimental ML arrival estimates, and sandbox ticket transactions separately from live transit operations.',
                ),
              ),
            ],
          ),
          const ExpansionTile(
            title: Text('What works when I have no internet connection?'),
            children: [
              Padding(
                padding: EdgeInsets.all(14),
                child: Text(
                  'You can view previously downloaded routes, saved bus stops, last-known schedules, purchased QR tickets, and travel instructions. Live tracking requires connectivity.',
                ),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const SectionHeader(title: 'Report an Issue'),
          const SizedBox(height: 10),
          Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                DropdownButtonFormField<String>(
                  isExpanded: true,
                  initialValue: _topic,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: const [
                    DropdownMenuItem(value: 'Ticketing & QR', child: Text('Ticketing & QR')),
                    DropdownMenuItem(value: 'Live Tracking', child: Text('Live Tracking')),
                    DropdownMenuItem(value: 'Eco-Points', child: Text('Eco-Points')),
                    DropdownMenuItem(value: 'Accessibility', child: Text('Accessibility')),
                  ],
                  onChanged: (v) {
                    if (v != null) setState(() => _topic = v);
                  },
                ),
                const SizedBox(height: 12),
                TextFormField(
                  key: const Key('support_message_input'),
                  controller: _messageController,
                  maxLines: 4,
                  decoration: const InputDecoration(
                    labelText: 'Describe your issue',
                    hintText: 'Include route code or stop name if applicable',
                  ),
                  validator: (v) => (v == null || v.trim().length < 10)
                      ? 'Please enter at least 10 characters'
                      : null,
                ),
                const SizedBox(height: 14),
                FilledButton(
                  key: const Key('support_submit_btn'),
                  onPressed: () {
                    if (!(_formKey.currentState?.validate() ?? false)) return;
                    _messageController.clear();
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(content: Text('Support request logged for $_topic (Local Preview)')),
                    );
                  },
                  child: const Text('Submit Request'),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
