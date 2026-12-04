import '../../core/api/api_endpoints.dart';
import '../models/storage_usage_model.dart';
import '../services/api_client.dart';

class StorageRepository {
  const StorageRepository(this._api);

  final ApiClient _api;

  Future<StorageUsage> usage() async {
    final response = await _api.get<Map<String, dynamic>>(ApiEndpoints.storageUsage);
    return StorageUsage.fromJson(asMap(response.data));
  }
}
