import 'package:geolocator/geolocator.dart';

class PassengerPosition {
  const PassengerPosition({
    required this.latitude,
    required this.longitude,
  });

  final double latitude;
  final double longitude;
}

class LocationPermissionResult {
  const LocationPermissionResult({
    required this.granted,
    this.position,
    this.message,
  });

  final bool granted;
  final PassengerPosition? position;
  final String? message;
}

/// Real-device GPS location permission & coordinate abstraction.
abstract class LocationService {
  Future<LocationPermissionResult> requestCurrentPosition();
}

class GeolocatorLocationService implements LocationService {
  @override
  Future<LocationPermissionResult> requestCurrentPosition() async {
    final serviceEnabled = await Geolocator.isLocationServiceEnabled();
    if (!serviceEnabled) {
      return const LocationPermissionResult(
        granted: false,
        message: 'Device location services are turned off.',
      );
    }

    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) {
      permission = await Geolocator.requestPermission();
    }

    if (permission == LocationPermission.denied ||
        permission == LocationPermission.deniedForever) {
      return const LocationPermissionResult(
        granted: false,
        message: 'Location permission was declined. Nearby stops use default city center.',
      );
    }

    final pos = await Geolocator.getCurrentPosition();
    return LocationPermissionResult(
      granted: true,
      position: PassengerPosition(latitude: pos.latitude, longitude: pos.longitude),
    );
  }
}
