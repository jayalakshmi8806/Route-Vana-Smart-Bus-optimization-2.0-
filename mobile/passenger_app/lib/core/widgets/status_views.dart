import 'package:flutter/material.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';

enum BadgeTone { info, eco, warning, danger }

class RouteVanaLoadingView extends StatelessWidget {
  const RouteVanaLoadingView({super.key, this.message = 'Loading transit data...'});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(),
              const SizedBox(height: 16),
              Text(message, style: Theme.of(context).textTheme.bodyMedium),
            ],
          ),
        ),
      ),
    );
  }
}

class RouteVanaEmptyView extends StatelessWidget {
  const RouteVanaEmptyView({
    super.key,
    required this.icon,
    required this.title,
    required this.subtitle,
    this.actionLabel,
    this.onAction,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Semantics(
      liveRegion: true,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ExcludeSemantics(
                child: Icon(icon, size: 48, color: RouteVanaColors.ecoText(context)),
              ),
              const SizedBox(height: 12),
              Text(title, style: textTheme.titleLarge, textAlign: TextAlign.center),
              const SizedBox(height: 8),
              Text(subtitle, style: textTheme.bodyMedium, textAlign: TextAlign.center),
              if (actionLabel != null && onAction != null) ...[
                const SizedBox(height: 16),
                FilledButton(onPressed: onAction, child: Text(actionLabel!)),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class RouteVanaErrorView extends StatelessWidget {
  const RouteVanaErrorView({
    super.key,
    required this.message,
    this.onRetry,
  });

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Semantics(
      liveRegion: true,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ExcludeSemantics(
                child: Icon(Icons.error_outline, size: 48, color: RouteVanaColors.dangerText(context)),
              ),
              const SizedBox(height: 12),
              Text('Something went wrong', style: textTheme.titleLarge),
              const SizedBox(height: 8),
              Text(message, style: textTheme.bodyMedium, textAlign: TextAlign.center),
              if (onRetry != null) ...[
                const SizedBox(height: 16),
                OutlinedButton.icon(
                  onPressed: onRetry,
                  icon: const Icon(Icons.refresh),
                  label: const Text('Retry'),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class ProvenanceBadge extends StatelessWidget {
  const ProvenanceBadge({
    super.key,
    required this.label,
    this.tone = BadgeTone.info,
  });

  final String label;
  final BadgeTone tone;

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;

    final (Color bg, Color fg, Color border) = switch (tone) {
      BadgeTone.eco => isDark
          ? (const Color(0xFF144233), RouteVanaColors.ecoGreenAccessibleDark, const Color(0xFF25B779))
          : (const Color(0xFFDDF5E9), RouteVanaColors.ecoGreenAccessibleLight, const Color(0xFF7FD7AE)),
      BadgeTone.warning => isDark
          ? (const Color(0xFF423212), RouteVanaColors.trafficModerateDark, const Color(0xFFB45309))
          : (const Color(0xFFFEF3C7), RouteVanaColors.trafficModerateLight, const Color(0xFFF59E0B)),
      BadgeTone.danger => isDark
          ? (const Color(0xFF4A1D22), RouteVanaColors.trafficHeavyDark, const Color(0xFFDC2626))
          : (const Color(0xFFFEE2E2), RouteVanaColors.trafficHeavyLight, const Color(0xFFEF4444)),
      BadgeTone.info => isDark
          ? (const Color(0xFF1A3A54), RouteVanaColors.infoAccessibleDark, const Color(0xFF3B82F6))
          : (const Color(0xFFE2ECF7), RouteVanaColors.mobilityBlue, const Color(0xFF93B4D8)),
    };

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: border),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.bodyMedium?.copyWith(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: fg,
            ),
      ),
    );
  }
}

class SectionHeader extends StatelessWidget {
  const SectionHeader({super.key, required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      header: true,
      child: Text(title, style: Theme.of(context).textTheme.titleLarge),
    );
  }
}
