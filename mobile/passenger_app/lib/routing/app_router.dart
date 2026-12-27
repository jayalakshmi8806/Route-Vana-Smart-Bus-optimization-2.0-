import 'package:go_router/go_router.dart';
import 'package:routevana_passenger/core/widgets/scaffold_with_nav_bar.dart';
import 'package:routevana_passenger/features/authentication/auth_screens.dart';
import 'package:routevana_passenger/features/home/home_screen.dart';
import 'package:routevana_passenger/features/maps/tracking_and_stops_screens.dart';
import 'package:routevana_passenger/features/payments/payments_screen.dart';
import 'package:routevana_passenger/features/predictions/predictions_and_crowd_screens.dart';
import 'package:routevana_passenger/features/profile/profile_and_utility_screens.dart';
import 'package:routevana_passenger/features/rewards/rewards_screen.dart';
import 'package:routevana_passenger/features/routes/routes_screens.dart';
import 'package:routevana_passenger/features/sustainability/sustainability_screen.dart';
import 'package:routevana_passenger/features/ticketing/ticketing_screens.dart';
import 'package:routevana_passenger/providers/app_providers.dart';

class AppRoutes {
  const AppRoutes._();

  static const String splash = '/splash';
  static const String onboarding = '/onboarding';
  static const String auth = '/auth';
  static const String home = '/home';
  static const String routes = '/routes';
  static const String tickets = '/tickets';
  static const String profile = '/profile';
  static const String tracking = '/tracking';
  static const String predictions = '/predictions';
  static const String nearbyStops = '/stops';
  static const String crowd = '/crowd';
  static const String bookTicket = '/tickets/book';
  static const String payments = '/payments';
  static const String rewards = '/rewards';
  static const String sustainability = '/sustainability';
  static const String history = '/history';
  static const String notifications = '/notifications';
  static const String offline = '/offline';
  static const String support = '/support';
}

GoRouter createAppRouter(SessionViewModel session) {
  return GoRouter(
    initialLocation: AppRoutes.splash,
    refreshListenable: session,
    redirect: (context, state) {
      final loc = state.matchedLocation;

      if (!session.initialized) {
        return loc == AppRoutes.splash ? null : AppRoutes.splash;
      }

      if (!session.hasOnboarded) {
        return loc == AppRoutes.onboarding ? null : AppRoutes.onboarding;
      }

      if (!session.isAuthenticated) {
        if (loc == AppRoutes.auth || loc == AppRoutes.offline || loc == AppRoutes.support) {
          return null;
        }
        return AppRoutes.auth;
      }

      if (loc == AppRoutes.splash || loc == AppRoutes.onboarding || loc == AppRoutes.auth) {
        return AppRoutes.home;
      }
      return null;
    },
    routes: [
      GoRoute(
        path: AppRoutes.splash,
        builder: (context, state) => const SplashScreen(),
      ),
      GoRoute(
        path: AppRoutes.onboarding,
        builder: (context, state) => const OnboardingScreen(),
      ),
      GoRoute(
        path: AppRoutes.auth,
        builder: (context, state) => const AuthScreen(),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) =>
            ScaffoldWithNavBar(navigationShell: navigationShell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.home,
                builder: (context, state) => const HomeDashboardScreen(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.routes,
                builder: (context, state) => const SearchRoutesScreen(),
                routes: [
                  GoRoute(
                    path: ':routeId',
                    builder: (context, state) => RouteDetailsScreen(
                      routeId: state.pathParameters['routeId']!,
                    ),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.tickets,
                builder: (context, state) => const DigitalTicketWalletScreen(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.profile,
                builder: (context, state) => const UserProfileScreen(),
              ),
            ],
          ),
        ],
      ),
      GoRoute(
        path: AppRoutes.tracking,
        builder: (context, state) => const LiveBusTrackingScreen(),
      ),
      GoRoute(
        path: AppRoutes.predictions,
        builder: (context, state) => const BusArrivalPredictionScreen(),
      ),
      GoRoute(
        path: AppRoutes.nearbyStops,
        builder: (context, state) => const NearbyBusStopsScreen(),
      ),
      GoRoute(
        path: AppRoutes.crowd,
        builder: (context, state) => const SeatCrowdAvailabilityScreen(),
      ),
      GoRoute(
        path: AppRoutes.bookTicket,
        builder: (context, state) => QrTicketBookingScreen(
          initialRouteId: state.uri.queryParameters['routeId'],
        ),
      ),
      GoRoute(
        path: AppRoutes.payments,
        builder: (context, state) => const PaymentHistoryScreen(),
      ),
      GoRoute(
        path: AppRoutes.rewards,
        builder: (context, state) => const EcoPointsDashboardScreen(),
      ),
      GoRoute(
        path: AppRoutes.sustainability,
        builder: (context, state) => const CarbonFootprintDashboardScreen(),
      ),
      GoRoute(
        path: AppRoutes.history,
        builder: (context, state) => const TravelHistoryScreen(),
      ),
      GoRoute(
        path: AppRoutes.notifications,
        builder: (context, state) => const NotificationsScreen(),
      ),
      GoRoute(
        path: AppRoutes.offline,
        builder: (context, state) => const OfflineTravelInfoScreen(),
      ),
      GoRoute(
        path: AppRoutes.support,
        builder: (context, state) => const HelpSupportScreen(),
      ),
    ],
  );
}
