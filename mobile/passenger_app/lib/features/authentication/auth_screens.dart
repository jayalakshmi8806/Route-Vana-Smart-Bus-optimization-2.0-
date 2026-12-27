import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:routevana_passenger/config/app_config.dart';
import 'package:routevana_passenger/core/theme/routevana_theme.dart';
import 'package:routevana_passenger/core/widgets/routevana_mark.dart';
import 'package:routevana_passenger/core/widgets/status_views.dart';
import 'package:routevana_passenger/providers/app_providers.dart';
import 'package:routevana_passenger/routing/app_router.dart';

/// 1. Splash Screen
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final session = context.read<SessionViewModel>();
      if (!session.initialized) {
        session.bootstrap();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: RouteVanaColors.deepForest,
      body: SafeArea(
        child: Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const RouteVanaMark(size: 88, darkBackground: true),
                const SizedBox(height: 20),
                Text(
                  AppConfig.appName,
                  style: Theme.of(context).textTheme.displaySmall?.copyWith(
                        color: RouteVanaColors.white,
                      ),
                ),
                const SizedBox(height: 6),
                Text(
                  AppConfig.tagline,
                  style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                        color: RouteVanaColors.ecoGreen,
                        fontWeight: FontWeight.w600,
                      ),
                ),
                const SizedBox(height: 28),
                Semantics(
                  label: 'Loading RouteVana session',
                  child: const CircularProgressIndicator(color: RouteVanaColors.ecoGreen),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// 2. Onboarding Screen
class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _controller = PageController();
  int _pageIndex = 0;

  static const List<({IconData icon, String title, String body})> _slides = [
    (
      icon: Icons.directions_bus_filled,
      title: 'Move Smarter Every Day',
      body: 'Discover optimized bus routes, nearby stops, and clear arrival estimates in one calm view.',
    ),
    (
      icon: Icons.eco_outlined,
      title: 'Move Greener with EV Priority',
      body: 'Choose electric transit corridors, estimate emissions avoided, and earn verified Eco-Points.',
    ),
    (
      icon: Icons.qr_code_2,
      title: 'Seamless QR Ticketing & Offline Access',
      body: 'Keep your digital tickets, saved stops, and schedules ready even without signal.',
    ),
  ];

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final textTheme = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      RouteVanaMark(size: 32, decorative: true),
                      SizedBox(width: 10),
                      Text('RouteVana', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 18)),
                    ],
                  ),
                  TextButton(
                    onPressed: () => context.read<SessionViewModel>().completeOnboarding(),
                    child: const Text('Skip'),
                  ),
                ],
              ),
              Expanded(
                child: PageView.builder(
                  controller: _controller,
                  itemCount: _slides.length,
                  onPageChanged: (idx) => setState(() => _pageIndex = idx),
                  itemBuilder: (context, idx) {
                    final slide = _slides[idx];
                    return Center(
                      child: SingleChildScrollView(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            ExcludeSemantics(
                              child: CircleAvatar(
                                radius: 48,
                                backgroundColor: RouteVanaColors.ecoGreen.withAlpha(32),
                                child: Icon(
                                  slide.icon,
                                  size: 48,
                                  color: RouteVanaColors.ecoText(context),
                                ),
                              ),
                            ),
                            const SizedBox(height: 24),
                            Text(slide.title, style: textTheme.headlineSmall, textAlign: TextAlign.center),
                            const SizedBox(height: 12),
                            Text(slide.body, style: textTheme.bodyMedium, textAlign: TextAlign.center),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
              Semantics(
                label: 'Onboarding step ${_pageIndex + 1} of ${_slides.length}',
                child: ExcludeSemantics(
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: List<Widget>.generate(
                      _slides.length,
                      (i) => Container(
                        margin: const EdgeInsets.symmetric(horizontal: 4),
                        width: _pageIndex == i ? 24 : 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: _pageIndex == i
                              ? RouteVanaColors.ecoGreen
                              : RouteVanaColors.lightBorder,
                          borderRadius: BorderRadius.circular(99),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 20),
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  onPressed: () {
                    if (_pageIndex < _slides.length - 1) {
                      _controller.nextPage(
                        duration: const Duration(milliseconds: 250),
                        curve: Curves.easeOut,
                      );
                    } else {
                      context.read<SessionViewModel>().completeOnboarding();
                    }
                  },
                  child: Text(_pageIndex < _slides.length - 1 ? 'Next' : 'Get Started'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// 3. Sign Up / Login Screen (Email/Password, Google, Phone OTP)
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key});

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final GlobalKey<FormState> _formKey = GlobalKey<FormState>();
  final TextEditingController _emailController = TextEditingController();
  final TextEditingController _passwordController = TextEditingController();
  final TextEditingController _phoneController = TextEditingController();
  bool _isSignUp = false;
  bool _phoneMode = false;
  bool _obscurePassword = true;

  @override
  void dispose() {
    _emailController.dispose();
    _passwordController.dispose();
    _phoneController.dispose();
    super.dispose();
  }

  Future<void> _submitForm() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    final session = context.read<SessionViewModel>();
    await session.signIn(
      identifier: _phoneMode ? _phoneController.text : _emailController.text,
      provider: _phoneMode ? 'phone' : 'password',
    );
  }

  @override
  Widget build(BuildContext context) {
    final session = context.watch<SessionViewModel>();
    final textTheme = Theme.of(context).textTheme;
    final dangerColor = RouteVanaColors.dangerText(context);

    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const SizedBox(height: 12),
                  const Row(
                    children: [
                      RouteVanaMark(size: 40, decorative: true),
                      SizedBox(width: 12),
                      Text('RouteVana', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 22)),
                    ],
                  ),
                  const SizedBox(height: 8),
                  const Wrap(
                    spacing: 8,
                    children: [
                      ProvenanceBadge(label: 'Firebase Auth Ready (/api/v1/auth/session)'),
                    ],
                  ),
                  const SizedBox(height: 20),
                  Semantics(
                    header: true,
                    child: Text(
                      _isSignUp ? 'Create your commuter account' : 'Welcome back',
                      style: textTheme.headlineSmall,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Sign in with email, Google, or Phone OTP to sync tickets and Eco-Points.',
                    style: textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 20),
                  SegmentedButton<bool>(
                    segments: const [
                      ButtonSegment<bool>(
                        value: false,
                        label: Text('Email & Password'),
                        icon: Icon(Icons.email_outlined),
                      ),
                      ButtonSegment<bool>(
                        value: true,
                        label: Text('Phone OTP'),
                        icon: Icon(Icons.sms_outlined),
                      ),
                    ],
                    selected: <bool>{_phoneMode},
                    onSelectionChanged: (val) => setState(() => _phoneMode = val.first),
                  ),
                  const SizedBox(height: 20),
                  if (session.errorMessage != null) ...[
                    Semantics(
                      container: true,
                      liveRegion: true,
                      child: Card(
                        color: dangerColor.withAlpha(24),
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Row(
                            children: [
                              Icon(Icons.error_outline, color: dangerColor),
                              const SizedBox(width: 10),
                              Expanded(
                                child: Text(
                                  session.errorMessage!,
                                  style: TextStyle(color: dangerColor, fontWeight: FontWeight.w600),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                  ],
                  Form(
                    key: _formKey,
                    child: AutofillGroup(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          if (!_phoneMode) ...[
                            TextFormField(
                              key: const Key('auth_email_field'),
                              controller: _emailController,
                              keyboardType: TextInputType.emailAddress,
                              textInputAction: TextInputAction.next,
                              autofillHints: const <String>[AutofillHints.email],
                              decoration: const InputDecoration(
                                labelText: 'Email address',
                                hintText: 'commuter@routevana.example',
                                prefixIcon: Icon(Icons.email_outlined),
                              ),
                              validator: (value) {
                                final v = value?.trim() ?? '';
                                if (v.isEmpty || !v.contains('@') || !v.contains('.')) {
                                  return 'Enter a valid email address';
                                }
                                return null;
                              },
                            ),
                            const SizedBox(height: 14),
                            TextFormField(
                              key: const Key('auth_password_field'),
                              controller: _passwordController,
                              obscureText: _obscurePassword,
                              textInputAction: TextInputAction.done,
                              autofillHints: const <String>[AutofillHints.password],
                              onFieldSubmitted: (_) => _submitForm(),
                              decoration: InputDecoration(
                                labelText: 'Password',
                                prefixIcon: const Icon(Icons.lock_outline),
                                suffixIcon: IconButton(
                                  tooltip: _obscurePassword ? 'Show password' : 'Hide password',
                                  onPressed: () =>
                                      setState(() => _obscurePassword = !_obscurePassword),
                                  icon: Icon(
                                    _obscurePassword ? Icons.visibility_outlined : Icons.visibility_off_outlined,
                                  ),
                                ),
                              ),
                              validator: (value) {
                                if ((value ?? '').length < 6) {
                                  return 'Password must be at least 6 characters';
                                }
                                return null;
                              },
                            ),
                          ] else ...[
                            TextFormField(
                              key: const Key('auth_phone_field'),
                              controller: _phoneController,
                              keyboardType: TextInputType.phone,
                              textInputAction: TextInputAction.done,
                              autofillHints: const <String>[AutofillHints.telephoneNumber],
                              onFieldSubmitted: (_) => _submitForm(),
                              decoration: const InputDecoration(
                                labelText: 'Mobile number (with country code)',
                                hintText: '+15550109999',
                                prefixIcon: Icon(Icons.phone_outlined),
                              ),
                              validator: (value) {
                                final v = value?.trim() ?? '';
                                if (v.length < 8) {
                                  return 'Enter a valid phone number';
                                }
                                return null;
                              },
                            ),
                          ],
                          const SizedBox(height: 20),
                          FilledButton(
                            key: const Key('auth_submit_button'),
                            onPressed: session.isLoading ? null : _submitForm,
                            child: session.isLoading
                                ? const SizedBox(
                                    width: 20,
                                    height: 20,
                                    child: CircularProgressIndicator(strokeWidth: 2),
                                  )
                                : Text(
                                    _phoneMode
                                        ? 'Continue with Phone OTP'
                                        : (_isSignUp ? 'Create Account' : 'Sign In'),
                                  ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    onPressed: session.isLoading
                        ? null
                        : () => session.signIn(
                              identifier: 'google-commuter@routevana.example',
                              provider: 'google.com',
                            ),
                    icon: const Icon(Icons.g_mobiledata, size: 28),
                    label: const Text('Continue with Google'),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    runSpacing: 8,
                    children: [
                      TextButton(
                        onPressed: () => setState(() => _isSignUp = !_isSignUp),
                        child: Text(_isSignUp ? 'Already have an account? Sign In' : 'New commuter? Sign Up'),
                      ),
                      TextButton(
                        onPressed: () => context.push(AppRoutes.offline),
                        child: const Text('Offline Info'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
