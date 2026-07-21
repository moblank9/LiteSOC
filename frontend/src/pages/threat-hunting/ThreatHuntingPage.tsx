import { useState, useEffect, useCallback } from 'react';
import {
  Search,
  Globe,
  Hash,
  Link,
  ShieldAlert,
  Loader2,
  RefreshCw,
  Plus,
  X,
  Trash2,
  ExternalLink,
  Filter,
  AlertTriangle,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import { fetchApi } from '@/utils/api';
import { IOC, ThreatFeed, SecurityEvent, PaginatedResponse } from '@/types';

type IOCTypeFilter = 'ip' | 'domain' | 'hash' | 'url' | 'cve';

interface FeedFormData {
  name: string;
  url: string;
  feed_type: string;
  refresh_interval: string;
}

const IOC_TYPE_ICONS: Record<string, typeof Globe> = {
  ip: Globe,
  domain: Globe,
  hash: Hash,
  url: Link,
  email: ShieldAlert,
};

const IOC_TYPE_BADGES: Record<string, string> = {
  ip: 'bg-blue-500/20 text-blue-400 border border-blue-500/30',
  domain: 'bg-purple-500/20 text-purple-400 border border-purple-500/30',
  hash: 'bg-amber-500/20 text-amber-400 border border-amber-500/30',
  url: 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/30',
  email: 'bg-pink-500/20 text-pink-400 border border-pink-500/30',
};

const HUNTING_QUERIES = [
  { title: 'Failed logons from unique IPs', query: 'event_type:authentication AND status:failed | unique source_ip' },
  { title: 'PowerShell executions', query: 'event_type:process AND process_name:powershell.exe' },
  { title: 'New scheduled tasks', query: 'event_type:scheduled_task AND action:created' },
  { title: 'DNS queries to known bad domains', query: 'event_type:dns AND threat_intel:malicious' },
  { title: 'Unusual process names', query: 'event_type:process AND anomaly:true' },
  { title: 'Lateral movement attempts', query: 'event_type:authentication AND source_ip != destination_ip AND count>10' },
];

export default function ThreatHuntingPage() {
  const [searchQuery, setSearchQuery] = useState('');
  const [activeFilter, setActiveFilter] = useState<IOCTypeFilter | null>(null);
  const [searchResults, setSearchResults] = useState<IOC[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);

  const [feeds, setFeeds] = useState<ThreatFeed[]>([]);
  const [feedsLoading, setFeedsLoading] = useState(false);
  const [showFeedModal, setShowFeedModal] = useState(false);
  const [feedForm, setFeedForm] = useState<FeedFormData>({ name: '', url: '', feed_type: 'stix', refresh_interval: '3600' });
  const [feedSaving, setFeedSaving] = useState(false);
  const [feedError, setFeedError] = useState('');

  const [totalIOCs, setTotalIOCs] = useState(0);
  const [recentIOCs, setRecentIOCs] = useState<IOC[]>([]);

  const [queryResults, setQueryResults] = useState<SecurityEvent[] | null>(null);
  const [queryLoading, setQueryLoading] = useState(false);
  const [activeQuery, setActiveQuery] = useState<string | null>(null);

  const [iocCheckValue, setIocCheckValue] = useState('');
  const [iocCheckResult, setIocCheckResult] = useState<IOC | null>(null);
  const [iocCheckLoading, setIocCheckLoading] = useState(false);
  const [iocCheckDone, setIocCheckDone] = useState(false);

  const fetchFeeds = useCallback(async () => {
    setFeedsLoading(true);
    try {
      const data = await fetchApi<{ items: ThreatFeed[]; total: number }>('/threat-intel/feeds');
      setFeeds(data.items || []);
    } catch {
      setFeeds([]);
    } finally {
      setFeedsLoading(false);
    }
  }, []);

  const fetchRecentIOCs = useCallback(async () => {
    try {
      const data = await fetchApi<PaginatedResponse<IOC>>('/threat-intel/iocs?page_size=5&sort=-last_seen');
      setRecentIOCs(data.items || []);
      setTotalIOCs(data.total || 0);
    } catch {
      setRecentIOCs([]);
    }
  }, []);

  useEffect(() => {
    fetchFeeds();
    fetchRecentIOCs();
  }, [fetchFeeds, fetchRecentIOCs]);

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearchLoading(true);
    setSearchResults([]);
    try {
      const params = new URLSearchParams({ q: searchQuery });
      if (activeFilter) params.set('ioc_type', activeFilter);
      const data = await fetchApi<PaginatedResponse<IOC>>(`/threat-intel/iocs?${params.toString()}`);
      setSearchResults(data.items || []);
    } catch {
      setSearchResults([]);
    } finally {
      setSearchLoading(false);
    }
  };

  const handleCreateFeed = async () => {
    setFeedError('');
    if (!feedForm.name.trim() || !feedForm.url.trim()) {
      setFeedError('Name and URL are required');
      return;
    }
    setFeedSaving(true);
    try {
      await fetchApi('/threat-intel/feeds', {
        method: 'POST',
        body: JSON.stringify({
          name: feedForm.name,
          url: feedForm.url,
          feed_type: feedForm.feed_type,
          refresh_interval: parseInt(feedForm.refresh_interval) || 3600,
          is_enabled: true,
        }),
      });
      setShowFeedModal(false);
      setFeedForm({ name: '', url: '', feed_type: 'stix', refresh_interval: '3600' });
      fetchFeeds();
    } catch (err) {
      setFeedError(err instanceof Error ? err.message : 'Failed to create feed');
    } finally {
      setFeedSaving(false);
    }
  };

  const handleDeleteFeed = async (id: number) => {
    if (!confirm('Delete this threat feed?')) return;
    try {
      await fetchApi(`/threat-intel/feeds/${id}`, { method: 'DELETE' });
      fetchFeeds();
    } catch {
      // silently fail
    }
  };

  const handleRunQuery = async (query: string, title: string) => {
    setActiveQuery(title);
    setQueryLoading(true);
    setQueryResults(null);
    try {
      const data = await fetchApi<PaginatedResponse<SecurityEvent>>(`/events?q=${encodeURIComponent(query)}&page_size=20`);
      setQueryResults(data.items || []);
    } catch {
      setQueryResults([]);
    } finally {
      setQueryLoading(false);
    }
  };

  const handleCheckIOC = async () => {
    if (!iocCheckValue.trim()) return;
    setIocCheckLoading(true);
    setIocCheckDone(false);
    setIocCheckResult(null);
    try {
      const data = await fetchApi<{ found: boolean; ioc: IOC | null }>(`/threat-intel/check?value=${encodeURIComponent(iocCheckValue)}`);
      setIocCheckResult(data.found ? data.ioc : null);
    } catch {
      setIocCheckResult(null);
    } finally {
      setIocCheckLoading(false);
      setIocCheckDone(true);
    }
  };

  const formatDate = (s: string | null) => {
    if (!s) return '—';
    return new Date(s).toLocaleString();
  };

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Threat Hunting</h1>
          <p className="text-sm text-gray-400 mt-1">Search for threats, IOCs, and investigate indicators</p>
        </div>
      </div>

      {/* Search Section */}
      <div className="card space-y-4">
        <div className="flex gap-3">
          <div className="relative flex-1">
            <Search size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Search for threats, IOCs, or indicators..."
              className="input-field w-full pl-10"
            />
          </div>
          <button onClick={handleSearch} disabled={searchLoading} className="btn-primary flex items-center gap-2">
            {searchLoading ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}
            Search
          </button>
        </div>
        <div className="flex gap-2">
          {(['ip', 'domain', 'hash', 'url', 'cve'] as IOCTypeFilter[]).map((type) => (
            <button
              key={type}
              onClick={() => setActiveFilter(activeFilter === type ? null : type)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                activeFilter === type
                  ? 'bg-blue-600/20 text-blue-400 border-blue-500/30'
                  : 'bg-gray-800/60 text-gray-400 border-gray-700 hover:text-gray-200 hover:border-gray-600'
              }`}
            >
              {type.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Search Results */}
      {searchResults.length > 0 && (
        <div className="card">
          <h2 className="text-lg font-semibold text-white mb-4">Search Results ({searchResults.length})</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-800">
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">Indicator</th>
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">Type</th>
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">First Seen</th>
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">Last Seen</th>
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">Source</th>
                  <th className="text-left py-3 px-4 text-gray-400 font-medium">Confidence</th>
                </tr>
              </thead>
              <tbody>
                {searchResults.map((ioc) => {
                  const Icon = IOC_TYPE_ICONS[ioc.ioc_type] || Globe;
                  return (
                    <tr key={ioc.id} className="border-b border-gray-800/50 hover:bg-gray-800/30">
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <Icon size={14} className="text-gray-400" />
                          <span className="text-gray-200 font-mono text-xs">{ioc.value}</span>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${IOC_TYPE_BADGES[ioc.ioc_type] || ''}`}>
                          {ioc.ioc_type.toUpperCase()}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(ioc.first_seen)}</td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{formatDate(ioc.last_seen)}</td>
                      <td className="py-3 px-4 text-gray-400 text-xs">{ioc.threat_feed?.name || '—'}</td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <div className="w-16 h-1.5 bg-gray-800 rounded-full overflow-hidden">
                            <div
                              className={`h-full rounded-full ${
                                ioc.confidence >= 80 ? 'bg-green-500' : ioc.confidence >= 50 ? 'bg-yellow-500' : 'bg-red-500'
                              }`}
                              style={{ width: `${ioc.confidence}%` }}
                            />
                          </div>
                          <span className="text-xs text-gray-400">{ioc.confidence}%</span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Threat Intelligence Feeds */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-white">Threat Intelligence Feeds</h2>
            <button onClick={() => setShowFeedModal(true)} className="btn-primary flex items-center gap-2 text-sm py-1.5 px-3">
              <Plus size={14} />
              Add Feed
            </button>
          </div>

          <div className="grid grid-cols-2 gap-3 mb-4">
            <div className="bg-gray-800/50 rounded-lg p-3 border border-gray-800">
              <p className="text-xs text-gray-400">Total IOCs</p>
              <p className="text-2xl font-bold text-white mt-1">{totalIOCs.toLocaleString()}</p>
            </div>
            <div className="bg-gray-800/50 rounded-lg p-3 border border-gray-800">
              <p className="text-xs text-gray-400">Active Feeds</p>
              <p className="text-2xl font-bold text-white mt-1">{feeds.filter((f) => f.is_enabled).length}</p>
            </div>
          </div>

          {feedsLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 size={20} className="animate-spin text-gray-500" />
            </div>
          ) : feeds.length === 0 ? (
            <p className="text-sm text-gray-500 text-center py-8">No feeds configured</p>
          ) : (
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {feeds.map((feed) => (
                <div key={feed.id} className="flex items-center justify-between p-3 bg-gray-800/40 rounded-lg border border-gray-800/50">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className={`w-2 h-2 rounded-full ${feed.is_enabled ? 'bg-green-500' : 'bg-gray-600'}`} />
                      <span className="text-sm font-medium text-gray-200 truncate">{feed.name}</span>
                    </div>
                    <div className="flex items-center gap-3 mt-1 text-xs text-gray-500">
                      <span className="uppercase font-medium">{feed.feed_type}</span>
                      <span>{feed.ioc_count} IOCs</span>
                      <span>{formatDate(feed.last_fetched)}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => handleDeleteFeed(feed.id)}
                      className="p-1.5 rounded text-gray-500 hover:text-red-400 hover:bg-gray-800 transition-colors"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Recent IOCs */}
          <div className="mt-4 pt-4 border-t border-gray-800">
            <h3 className="text-sm font-medium text-gray-300 mb-3">Recent IOCs</h3>
            {recentIOCs.length === 0 ? (
              <p className="text-xs text-gray-500">No recent IOCs</p>
            ) : (
              <div className="space-y-1.5">
                {recentIOCs.map((ioc) => {
                  const Icon = IOC_TYPE_ICONS[ioc.ioc_type] || Globe;
                  return (
                    <div key={ioc.id} className="flex items-center gap-2 text-xs">
                      <Icon size={12} className="text-gray-500" />
                      <span className="font-mono text-gray-300 truncate">{ioc.value}</span>
                      <span className={`ml-auto px-1.5 py-0.5 rounded text-[10px] font-medium ${IOC_TYPE_BADGES[ioc.ioc_type] || ''}`}>
                        {ioc.ioc_type.toUpperCase()}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* IOC Check */}
        <div className="space-y-6">
          <div className="card">
            <h2 className="text-lg font-semibold text-white mb-4">IOC Check</h2>
            <p className="text-sm text-gray-400 mb-3">Check an IP, domain, or hash against threat intelligence</p>
            <div className="flex gap-3">
              <input
                type="text"
                value={iocCheckValue}
                onChange={(e) => setIocCheckValue(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleCheckIOC()}
                placeholder="e.g. 192.168.1.1, evil.com, d41d8cd98f..."
                className="input-field flex-1 font-mono text-sm"
              />
              <button onClick={handleCheckIOC} disabled={iocCheckLoading || !iocCheckValue.trim()} className="btn-primary flex items-center gap-2 text-sm">
                {iocCheckLoading ? <Loader2 size={14} className="animate-spin" /> : <ShieldAlert size={14} />}
                Check
              </button>
            </div>

            {iocCheckDone && (
              <div className={`mt-4 p-4 rounded-lg border ${
                iocCheckResult
                  ? 'bg-red-500/10 border-red-500/30'
                  : 'bg-green-500/10 border-green-500/30'
              }`}>
                {iocCheckResult ? (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2">
                      <AlertTriangle size={16} className="text-red-400" />
                      <span className="text-sm font-medium text-red-400">Threat Detected</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <span className="text-gray-400">Value: </span>
                        <span className="text-gray-200 font-mono">{iocCheckResult.value}</span>
                      </div>
                      <div>
                        <span className="text-gray-400">Type: </span>
                        <span className="text-gray-200">{iocCheckResult.ioc_type.toUpperCase()}</span>
                      </div>
                      <div>
                        <span className="text-gray-400">Confidence: </span>
                        <span className="text-gray-200">{iocCheckResult.confidence}%</span>
                      </div>
                      <div>
                        <span className="text-gray-400">Feed: </span>
                        <span className="text-gray-200">{iocCheckResult.threat_feed?.name || 'Unknown'}</span>
                      </div>
                    </div>
                    {iocCheckResult.tags.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1">
                        {iocCheckResult.tags.map((tag) => (
                          <span key={tag} className="text-[10px] bg-gray-800 text-gray-400 px-1.5 py-0.5 rounded">
                            {tag}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="flex items-center gap-2">
                    <CheckCircle2 size={16} className="text-green-400" />
                    <span className="text-sm text-green-400">No threat intelligence found for this indicator</span>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Hunting Query Templates */}
          <div className="card">
            <h2 className="text-lg font-semibold text-white mb-4">Hunting Query Templates</h2>
            <div className="space-y-2">
              {HUNTING_QUERIES.map((hq) => (
                <button
                  key={hq.title}
                  onClick={() => {
                    setSearchQuery(hq.query);
                    handleRunQuery(hq.query, hq.title);
                  }}
                  className={`w-full text-left p-3 rounded-lg border transition-colors ${
                    activeQuery === hq.title
                      ? 'bg-blue-600/10 border-blue-500/30 text-blue-300'
                      : 'bg-gray-800/40 border-gray-800/50 text-gray-300 hover:bg-gray-800/60 hover:border-gray-700'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <Search size={14} className="text-gray-500 shrink-0" />
                    <span className="text-sm">{hq.title}</span>
                  </div>
                </button>
              ))}
            </div>

            {queryLoading && (
              <div className="flex items-center justify-center py-6">
                <Loader2 size={20} className="animate-spin text-gray-500" />
              </div>
            )}

            {queryResults && !queryLoading && (
              <div className="mt-4 pt-4 border-t border-gray-800">
                <p className="text-xs text-gray-400 mb-2">{queryResults.length} results found</p>
                {queryResults.length === 0 ? (
                  <p className="text-sm text-gray-500 text-center py-4">No results</p>
                ) : (
                  <div className="space-y-1.5 max-h-60 overflow-y-auto">
                    {queryResults.map((ev) => (
                      <div key={ev.id} className="p-2 bg-gray-800/40 rounded border border-gray-800/50">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-medium text-gray-200 truncate">{ev.title}</span>
                          <span className={`badge-${ev.severity}`}>{ev.severity}</span>
                        </div>
                        <p className="text-[11px] text-gray-500 mt-0.5">{formatDate(ev.timestamp)}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Add Feed Modal */}
      {showFeedModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setShowFeedModal(false)} />
          <div className="relative bg-gray-900 border border-gray-800 rounded-xl shadow-2xl w-full max-w-lg mx-4 p-6">
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-lg font-semibold text-white">Add Threat Feed</h2>
              <button onClick={() => setShowFeedModal(false)} className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-gray-800 transition-colors">
                <X size={18} />
              </button>
            </div>

            {feedError && (
              <div className="bg-red-500/10 border border-red-500/30 rounded-lg px-4 py-3 text-sm text-red-400 mb-4">
                {feedError}
              </div>
            )}

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Name</label>
                <input
                  type="text"
                  value={feedForm.name}
                  onChange={(e) => setFeedForm({ ...feedForm, name: e.target.value })}
                  className="input-field w-full"
                  placeholder="e.g. Abuse.ch URLhaus"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1.5">Feed URL</label>
                <input
                  type="text"
                  value={feedForm.url}
                  onChange={(e) => setFeedForm({ ...feedForm, url: e.target.value })}
                  className="input-field w-full font-mono text-sm"
                  placeholder="https://..."
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1.5">Feed Type</label>
                  <select
                    value={feedForm.feed_type}
                    onChange={(e) => setFeedForm({ ...feedForm, feed_type: e.target.value })}
                    className="input-field w-full"
                  >
                    <option value="stix">STIX</option>
                    <option value="taxii">TAXII</option>
                    <option value="csv">CSV</option>
                    <option value="json">JSON</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1.5">Refresh Interval (sec)</label>
                  <input
                    type="number"
                    value={feedForm.refresh_interval}
                    onChange={(e) => setFeedForm({ ...feedForm, refresh_interval: e.target.value })}
                    className="input-field w-full"
                    min={60}
                  />
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-3 mt-6">
              <button onClick={() => setShowFeedModal(false)} className="btn-secondary text-sm">Cancel</button>
              <button onClick={handleCreateFeed} disabled={feedSaving} className="btn-primary flex items-center gap-2 text-sm">
                {feedSaving ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
                Create Feed
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
