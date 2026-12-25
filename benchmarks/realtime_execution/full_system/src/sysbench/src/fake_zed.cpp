// Stands for the ZED driver: it publishes the same colour image (BGRA, 1280x720 by default) and
// its calibration. The image is always the same and holds five ArUco markers. No GPU work is imitated.
#include <opencv2/objdetect/aruco_dictionary.hpp>
#include <opencv2/imgproc.hpp>
#include <memory>
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_components/register_node_macro.hpp"
#include "sensor_msgs/msg/camera_info.hpp"
#include "sensor_msgs/msg/image.hpp"
namespace sysbench
{
class FakeZed : public rclcpp::Node
{
public:
  explicit FakeZed(const rclcpp::NodeOptions & options)
  : Node("zed_node", options)
  {
    const int w = declare_parameter("width", 1280), h = declare_parameter("height", 720);
    const double hz = declare_parameter("rate", 30.0);
    best_effort_ = declare_parameter("best_effort", false);
    frame_ = declare_parameter("frame_id", std::string("bluerov/camera_down/optical_frame"));
    cv::Mat gray(h, w, CV_8UC1);
    cv::randn(gray, 128, 18);
    cv::GaussianBlur(gray, gray, {5, 5}, 0);
    const auto dictionary = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_1000);
    const double f = 0.547 * w;       // 700 px at 1280, as in a ZED at 720p.
    const int side = int(f * 0.3 / 4.0);  // A marker of 0.30 m, 4 m below.
    const int ids[] = {4, 100, 101, 102, 103};
    const double at[][2] = {{.5, .5}, {.15, .2}, {.85, .2}, {.15, .8}, {.85, .8}};
    for (int i = 0; i < 5; ++i) {
      const int pad = side / 4;
      cv::Mat marker, tile(side + 2 * pad, side + 2 * pad, CV_8UC1, cv::Scalar(235));
      dictionary.generateImageMarker(ids[i], side, marker, 1);
      marker.copyTo(tile(cv::Rect(pad, pad, side, side)));
      tile.copyTo(gray(cv::Rect(int(at[i][0] * w) - tile.cols / 2, int(at[i][1] * h) - tile.rows / 2, tile.cols, tile.rows)));
    }
    cv::Mat colour;
    cv::cvtColor(gray, colour, cv::COLOR_GRAY2BGRA);
    model_.header.frame_id = frame_;
    model_.width = w; model_.height = h; model_.encoding = "bgra8"; model_.step = w * 4;
    model_.data.assign(colour.data, colour.data + colour.total() * 4);
    info_.header.frame_id = frame_; info_.width = w; info_.height = h;
    info_.distortion_model = "plumb_bob"; info_.d.assign(5, 0.0);
    info_.k = {f, 0, w / 2.0, 0, f, h / 2.0, 0, 0, 1};
    info_.r = {1, 0, 0, 0, 1, 0, 0, 0, 1};
    info_.p = {f, 0, w / 2.0, 0, 0, f, h / 2.0, 0, 0, 0, 1, 0};
    const auto qos = best_effort_ ? rclcpp::QoS(1).best_effort() : rclcpp::QoS(10);
    image_ = create_publisher<sensor_msgs::msg::Image>("zed_node/rgb/image_rect_color", qos);
    camera_ = create_publisher<sensor_msgs::msg::CameraInfo>("zed_node/rgb/camera_info", qos);
    timer_ = create_wall_timer(std::chrono::duration<double>(1.0 / hz), [this] {
        auto message = std::make_unique<sensor_msgs::msg::Image>(model_);
        message->header.stamp = now();
        info_.header.stamp = message->header.stamp;
        camera_->publish(info_);
        image_->publish(std::move(message));
      });
  }
private:
  bool best_effort_;
  std::string frame_;
  sensor_msgs::msg::Image model_;
  sensor_msgs::msg::CameraInfo info_;
  rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr image_;
  rclcpp::Publisher<sensor_msgs::msg::CameraInfo>::SharedPtr camera_;
  rclcpp::TimerBase::SharedPtr timer_;
};
}
RCLCPP_COMPONENTS_REGISTER_NODE(sysbench::FakeZed)
