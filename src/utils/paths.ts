export function basePath(path: string, currentPath: string): string {
  const cleanPath = path.replace(/^\/+|\/+$/g, '');
  const currentSegments = currentPath.split('/').filter(Boolean);
  const prefix = currentSegments.length ? '../' : './';
  return `${prefix}${cleanPath ? `${cleanPath}/` : ''}index.html`;
}

export function assetPath(path: string, currentPath: string): string {
  const currentSegments = currentPath.split('/').filter(Boolean);
  return `${currentSegments.length ? '../' : './'}${path.replace(/^\/+/, '')}`;
}
