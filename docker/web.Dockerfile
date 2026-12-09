# CyberLab 占位 Web 镜像（F4；前端静态产物在 W3 接入）
FROM nginx:1.27-alpine

COPY docker/nginx.conf /etc/nginx/nginx.conf

# 非 root 运行所需的缓存目录属主（nginx:1.27-alpine 中为 root 所有）
RUN chown -R nginx:nginx /var/cache/nginx

# 非 root；监听 8080
USER nginx

EXPOSE 8080
