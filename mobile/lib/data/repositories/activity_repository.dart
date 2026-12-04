import '../../core/api/api_endpoints.dart';
import '../models/activity_model.dart';
import '../models/api_list.dart';
import '../services/api_client.dart';

class ActivityRepository {
  const ActivityRepository(this._api);

  final ApiClient _api;

  Future<ApiList<Activity>> list({int page = 1, int pageSize = 20}) async {
    final response = await _api.get<Map<String, dynamic>>(
      ApiEndpoints.activity,
      queryParameters: {'page': page, 'page_size': pageSize},
    );
    return ApiList<Activity>.fromJson(asMap(response.data), Activity.fromJson);
  }
}
